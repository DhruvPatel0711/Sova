// The SOVA window: a normal Windows window with the page desk.html, an icon near the clock, and Windows' own folder window.
// It decides nothing. Lines come in on stdin and go out on stdout:
//   in:  page {json} | theme dark/light/auto | hide | stay (hide, and say once that SOVA is still on)
//   out: ready | page {json} | folder PATH | close | quit
using System; using System.Drawing; using System.IO; using System.Runtime.InteropServices; using System.Windows.Forms;
using Microsoft.Web.WebView2.WinForms; using Microsoft.Win32;

[ComImport, Guid("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")] class OpenWindow { }

[ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IItem { void BindToHandler(IntPtr c, ref Guid h, ref Guid i, out IntPtr p); void GetParent(out IItem i); void GetDisplayName(uint kind, [MarshalAs(UnmanagedType.LPWStr)] out string name); }

[ComImport, Guid("42F85136-DB7E-439C-85F1-E4075D135FC8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IOpenWindow { // the order is Windows' own; what comes after GetResult is not used
  [PreserveSig] int Show(IntPtr owner); void SetFileTypes(uint n, IntPtr t); void SetFileTypeIndex(uint i); void GetFileTypeIndex(out uint i);
  void Advise(IntPtr e, out uint c); void Unadvise(uint c); void SetOptions(uint o); void GetOptions(out uint o);
  void SetDefaultFolder(IItem i); void SetFolder(IItem i); void GetFolder(out IItem i); void GetCurrentSelection(out IItem i);
  void SetFileName([MarshalAs(UnmanagedType.LPWStr)] string s); void GetFileName(out IntPtr s); void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string s);
  void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string s); void SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)] string s); void GetResult(out IItem i);
}

/// Tells the page where the user's pointer is, so that SOVA's eyes can follow it outside the window too. The position goes to the page and nowhere else.
static class Gaze {
  [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr h);
  public static void Follow(Form window, WebView2 web) {
    var last = new Point(int.MinValue, 0); int same = 0; var clock = new Timer { Interval = 50 };
    clock.Tick += (s, e) => {
      if (web.CoreWebView2 == null || !window.Visible || window.WindowState == FormWindowState.Minimized || window.Left < -30000) { last = new Point(int.MinValue, 0); return; } // nobody sees the eyes
      var at = web.PointToClient(Cursor.Position); if (at == last && ++same < 20) return; // sent again each second, because a page that is still loading misses it
      last = at; same = 0; double k = GetDpiForWindow(window.Handle) / 96.0;
      web.CoreWebView2.PostWebMessageAsJson("{\"eye\":[" + (int)(at.X / k) + "," + (int)(at.Y / k) + "]}");
    };
    clock.Start();
  }
}

class Desk : Form {
  [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h, int a, ref int v, int s);
  [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr h);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int RegisterWindowMessageW(string name);
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool AllowSetForegroundWindow(int process);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int hh, uint f);
  [StructLayout(LayoutKind.Sequential)] struct Box { public int left, top, right, bottom; }

  readonly WebView2 web = new WebView2 { Dock = DockStyle.Fill }; readonly NotifyIcon tray = new NotifyIcon();
  readonly Uri page; readonly string data; readonly int open; string theme = "auto"; bool told;

  public Desk(string page, string data, string open) {
    this.page = new Uri(page); this.data = data; this.open = RegisterWindowMessageW(open); Text = "SOVA"; AutoScaleMode = AutoScaleMode.None;
    var icon = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, @"..\sova.ico"); Icon = new Icon(icon, 256, 256);
    float k = GetDpiForWindow(Handle) / 96f; var room = Screen.PrimaryScreen.WorkingArea;
    MinimumSize = new Size((int)(420 * k), (int)(420 * k)); Size = new Size(Math.Min(room.Width, (int)(720 * k)), Math.Min(room.Height, (int)(860 * k)));
    StartPosition = FormStartPosition.Manual; Location = new Point(room.X + (room.Width - Width) / 2, room.Y + (room.Height - Height) / 2);
    Theme(); Controls.Add(web); Gaze.Follow(this, web);
    var menu = new ContextMenuStrip(); menu.Items.Add("Open SOVA", null, (s, e) => Reveal()); menu.Items.Add("Quit SOVA", null, (s, e) => Panel.Say("quit"));
    tray.Icon = new Icon(icon, SystemInformation.SmallIconSize); tray.Text = "SOVA"; tray.ContextMenuStrip = menu; tray.Visible = true;
    tray.MouseClick += (s, e) => { if (e.Button == MouseButtons.Left) Reveal(); };
    AppDomain.CurrentDomain.ProcessExit += (s, e) => { tray.Visible = false; }; // or the icon stays there until the mouse passes over it
    SystemEvents.UserPreferenceChanged += (s, e) => { if (IsHandleCreated) BeginInvoke((Action)Theme); };
  }

  protected override async void OnShown(EventArgs e) {
    base.OnShown(e);
    try { await Local.Open(web, data, page, Heard, () => { Theme(); web.Focus(); Panel.Say("ready"); }); }
    catch (Exception x) { MessageBox.Show(this, "SOVA could not draw its window: " + x.Message, "SOVA"); Environment.Exit(2); }
  }

  void Heard(string json) {
    if (json == "{\"add\":true}") BeginInvoke((Action)Choose); // not from inside the page's own message
    else { AllowSetForegroundWindow(-1); Panel.Say("page " + json); } // the pill is another program, and "Ask again" gives it the keyboard
  }

  void Choose() {
    var w = (IOpenWindow)new OpenWindow(); uint o; w.GetOptions(out o); w.SetOptions(o | 0x20 | 0x40); // folders, and only real ones
    w.SetTitle("Choose a folder SOVA may use"); w.SetOkButtonLabel("Allow this folder");
    if (w.Show(Handle) != 0) return; // cancelled
    IItem item; string path; w.GetResult(out item); item.GetDisplayName(0x80058000, out path); Panel.Say("folder " + path);
  }

  void Theme() {
    using (var r = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")) {
      bool dark = theme == "dark" || theme == "auto" && r != null && Equals(r.GetValue("AppsUseLightTheme", 1), 0); int on = dark ? 1 : 0;
      DwmSetWindowAttribute(Handle, 20, ref on, 4); BackColor = web.DefaultBackgroundColor = dark ? Color.FromArgb(12, 12, 12) : Color.FromArgb(244, 244, 244);
      if (web.CoreWebView2 != null) web.CoreWebView2.PostWebMessageAsJson("{\"dark\":" + (dark ? "true" : "false") + "}");
    }
  }

  void Reveal() { Show(); if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal; Activate(); SetForegroundWindow(Handle); web.Focus(); }

  public void Do(string text) {
    if (text.StartsWith("page ")) { if (web.CoreWebView2 != null) web.CoreWebView2.PostWebMessageAsJson(text.Substring(5)); }
    else if (text.StartsWith("theme ")) { theme = text.Substring(6); Theme(); }
    else if (text == "hide") Hide();
    else if (text == "stay") { Hide(); if (!told) tray.ShowBalloonTip(5000, "SOVA is still on", "Your shortcut works. Click this icon to open the window or quit.", ToolTipIcon.None); told = true; }
  }

  protected override void OnFormClosing(FormClosingEventArgs e) {
    if (e.CloseReason == CloseReason.UserClosing) { e.Cancel = true; Panel.Say("close"); } // Python knows if SOVA is on
    base.OnFormClosing(e);
  }
  protected override void OnFormClosed(FormClosedEventArgs e) { base.OnFormClosed(e); Environment.Exit(0); } // Windows shuts down, or Task Manager ends it

  protected override void WndProc(ref Message m) {
    if (m.Msg == open && open != 0) { Reveal(); return; }
    if (m.Msg == 0x2E0) { var b = (Box)Marshal.PtrToStructure(m.LParam, typeof(Box)); SetWindowPos(Handle, IntPtr.Zero, b.left, b.top, b.right - b.left, b.bottom - b.top, 0x14); } // moved to a screen with another scale
    base.WndProc(ref m);
  }
}
