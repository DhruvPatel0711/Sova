// SOVA's window: the web page (page.html) on glass drawn by the Windows compositor, plus the global shortcut.
// It decides nothing. Lines come in on stdin and go out on stdout:
//   in:  page {json} | focus | unfocus | solid on/off/auto | theme dark/light/auto | cursor WORDS (see Cursor.cs)
//   out: ready | shortcut taken | key down | key up MILLISECONDS | page {json} | cursor there
// With "app" as its second argument it is the SOVA window instead, in Desk.cs.
// Built by build.py with the C# 5 compiler that ships with Windows.
using System; using System.Drawing; using System.IO; using System.Numerics; using System.Runtime.InteropServices; using System.Text;
using System.Text.RegularExpressions; using System.Threading; using System.Windows.Forms;
using Microsoft.Web.WebView2.Core; using Microsoft.Web.WebView2.WinForms; using Microsoft.Win32;
using Windows.Graphics.Effects; using Windows.UI.Composition; using Windows.UI.Composition.Desktop;
using Color = Windows.UI.Color;

[ComImport, Guid("29E691FA-4567-4DCA-B319-D0F207EB6807"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface ICompositorDesktopInterop { void CreateDesktopWindowTarget(IntPtr hwnd, bool topmost, out DesktopWindowTarget target); void EnsureOnThread(uint id); }

[ComImport, Guid("2FC57384-A068-44D7-A331-30982FCF7177"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IGraphicsEffectD2D1Interop {
  [PreserveSig] int GetEffectId(out Guid id);
  [PreserveSig] int GetNamedPropertyMapping([MarshalAs(UnmanagedType.LPWStr)] string name, out uint index, out uint mapping);
  [PreserveSig] int GetPropertyCount(out uint count);
  [PreserveSig] int GetProperty(uint index, out IntPtr value);
  [PreserveSig] int GetSource(uint index, out IntPtr source);
  [PreserveSig] int GetSourceCount(out uint count);
}

// Direct2D's saturation effect at 0: removes the colour of whatever is behind the glass.
[ComVisible(true)]
public sealed class Grey : IGraphicsEffect, IGraphicsEffectSource, IGraphicsEffectD2D1Interop {
  public string Name { get; set; }
  public IGraphicsEffectSource Source;
  static IntPtr As(object o, string iid) { var u = Marshal.GetIUnknownForObject(o); var g = new Guid(iid); IntPtr p; Marshal.ThrowExceptionForHR(Marshal.QueryInterface(u, ref g, out p)); Marshal.Release(u); return p; }
  public int GetEffectId(out Guid id) { id = new Guid("5CB2D9CF-327D-459F-A0CE-40C0B2086BF7"); return 0; }
  public int GetNamedPropertyMapping(string n, out uint i, out uint m) { i = 0; m = 0; return unchecked((int)0x80070057); }
  public int GetPropertyCount(out uint c) { c = 1; return 0; }
  public int GetProperty(uint i, out IntPtr v) { v = Zero(); return 0; }
  // .NET turns PropertyValue.CreateSingle into a plain float, which the compositor rejects, so call Windows directly.
  [DllImport("combase.dll")] static extern int WindowsCreateString([MarshalAs(UnmanagedType.LPWStr)] string s, int n, out IntPtr h);
  [DllImport("combase.dll")] static extern int RoGetActivationFactory(IntPtr name, ref Guid iid, out IntPtr factory);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate int CreateSingle(IntPtr self, float value, out IntPtr result);
  static IntPtr Zero() {
    IntPtr name, f, r; var n = "Windows.Foundation.PropertyValue"; var iid = new Guid("629BDBC8-D932-4FF4-96B9-8D96C5C1E858");
    Marshal.ThrowExceptionForHR(WindowsCreateString(n, n.Length, out name)); Marshal.ThrowExceptionForHR(RoGetActivationFactory(name, ref iid, out f));
    var call = (CreateSingle)Marshal.GetDelegateForFunctionPointer(Marshal.ReadIntPtr(Marshal.ReadIntPtr(f), 14 * IntPtr.Size), typeof(CreateSingle));
    Marshal.ThrowExceptionForHR(call(f, 0f, out r)); var pv = new Guid("4BD682DD-7554-40E9-9A9B-82654EDE7E62"); IntPtr v; Marshal.ThrowExceptionForHR(Marshal.QueryInterface(r, ref pv, out v)); return v;
  }
  public int GetSource(uint i, out IntPtr s) { s = As(Source, "2D8F9DDC-4339-4EB9-9216-F9DEB75658A2"); return 0; }
  public int GetSourceCount(out uint c) { c = 1; return 0; }
}

// One local page, shut in: it can go nowhere, open nothing and ask Windows for nothing.
static class Local {
  public static async System.Threading.Tasks.Task Open(WebView2 web, string data, Uri page, Action<string> heard, Action loaded) {
    // A window that is off screen must stay ready to draw, and a local page needs no background network use.
    var options = new CoreWebView2EnvironmentOptions("--disable-features=CalculateNativeWinOcclusion,msSmartScreenProtection --disable-background-networking --disable-component-update");
    await web.EnsureCoreWebView2Async(await CoreWebView2Environment.CreateAsync(null, data, options));
    var core = web.CoreWebView2; var s = core.Settings;
    s.AreDevToolsEnabled = s.AreDefaultContextMenusEnabled = s.IsStatusBarEnabled = s.IsZoomControlEnabled = s.AreBrowserAcceleratorKeysEnabled = s.IsPasswordAutosaveEnabled = s.IsGeneralAutofillEnabled = s.AreHostObjectsAllowed = false;
    core.NavigationStarting += (o, a) => { if (new Uri(a.Uri) != page) a.Cancel = true; };
    core.NewWindowRequested += (o, a) => { a.Handled = true; };
    core.PermissionRequested += (o, a) => { a.State = CoreWebView2PermissionState.Deny; };
    core.ProcessFailed += (o, a) => Environment.Exit(3);
    core.WebMessageReceived += (o, a) => heard(a.WebMessageAsJson);
    core.NavigationCompleted += (o, a) => loaded();
    web.Source = page;
  }
}

class Bare : Form { // no frame, no taskbar button, no Alt+Tab entry, never takes focus unless told to
  public const int NoActivate = 0x08000000;
  readonly int extra;
  public Bare(int extra) { this.extra = extra; FormBorderStyle = FormBorderStyle.None; StartPosition = FormStartPosition.Manual; ShowInTaskbar = false; }
  protected override CreateParams CreateParams { get { var c = base.CreateParams; c.ExStyle |= NoActivate | 0x80 | 0x00200000 | 8 | extra; return c; } }
  protected override bool ShowWithoutActivation { get { return true; } }
  protected override void OnPaintBackground(PaintEventArgs e) { }
}

class Panel : Bare {
  [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h, int a, ref int v, int s);
  [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int hh, uint f);
  [DllImport("user32.dll")] static extern bool SetWindowDisplayAffinity(IntPtr h, uint a);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll", EntryPoint = "GetWindowLongPtrW")] static extern IntPtr GetLong(IntPtr h, int i);
  [DllImport("user32.dll", EntryPoint = "SetWindowLongPtrW")] static extern IntPtr SetLong(IntPtr h, int i, IntPtr v);
  [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr h, int id, uint mods, uint key);
  [DllImport("user32.dll")] static extern short GetAsyncKeyState(int key);

  const int Away = -32000, Margin = 48, Top = 24, Radius = 22, Glide = 280;
  readonly Bare shade = new Bare(0x80000 | 0x20); // the shadow: drawn behind, clicks pass through
  readonly Companion cursor = new Companion(Moves);
  readonly Compositor comp; readonly DesktopWindowTarget target, shadeTarget; readonly CubicBezierEasingFunction ease;
  readonly ContainerVisual body; readonly SpriteVisual glass, tint, shadow; readonly RectangleClip clip; readonly CompositionRoundedRectangleGeometry edge, shape;
  readonly CompositionColorBrush line; readonly DropShadow drop; readonly ShapeVisual edgeVisual, shapeVisual; readonly CompositionVisualSurface surface;
  readonly WebView2 web; readonly System.Windows.Forms.Timer settle = new System.Windows.Forms.Timer(), held = new System.Windows.Forms.Timer();
  readonly Uri page; readonly string data; readonly uint mods; readonly int[] keys;
  readonly System.Diagnostics.Stopwatch press = new System.Diagnostics.Stopwatch(); float k; int w, h, boxW, boxH; IntPtr before; string solid = "auto", theme = "auto";

  public Panel(string page, string data, uint mods, uint key) : base(0) {
    this.page = new Uri(page); this.data = data; this.mods = mods; Text = "SOVA pill"; shade.Text = "SOVA shadow";
    var list = new System.Collections.Generic.List<int> { (int)key }; if ((mods & 1) != 0) list.Add(0x12); if ((mods & 2) != 0) list.Add(0x11); if ((mods & 4) != 0) list.Add(0x10); keys = list.ToArray();
    int one = 1; k = GetDpiForWindow(Handle) / 96f; DwmSetWindowAttribute(Handle, 17, ref one, 4);
    comp = new Compositor(); var make = (ICompositorDesktopInterop)(object)comp;
    make.CreateDesktopWindowTarget(Handle, false, out target); make.CreateDesktopWindowTarget(shade.Handle, false, out shadeTarget);
    ease = comp.CreateCubicBezierEasingFunction(new Vector2(.16f, 1), new Vector2(.3f, 1));

    // Everything hangs from the middle of the top edge, so the window can change size while an edge is still moving.
    var root = comp.CreateContainerVisual(); root.RelativeSizeAdjustment = Vector2.One; target.Root = root;
    body = comp.CreateContainerVisual(); body.RelativeOffsetAdjustment = new Vector3(.5f, 0, 0); root.Children.InsertAtTop(body);
    clip = comp.CreateRectangleClip(); clip.TopLeftRadius = clip.TopRightRadius = clip.BottomLeftRadius = clip.BottomRightRadius = new Vector2(Radius * k, Radius * k); body.Clip = clip;
    var fx = comp.CreateEffectFactory(new Grey { Name = "grey", Source = new CompositionEffectSourceParameter("behind") }).CreateBrush(); fx.SetSourceParameter("behind", comp.CreateHostBackdropBrush());
    glass = comp.CreateSpriteVisual(); glass.Brush = fx; tint = comp.CreateSpriteVisual(); body.Children.InsertAtTop(glass); body.Children.InsertAtTop(tint);
    edge = comp.CreateRoundedRectangleGeometry(); edge.CornerRadius = new Vector2(Radius * k - .5f, Radius * k - .5f);
    var stroke = comp.CreateSpriteShape(edge); stroke.StrokeThickness = 1; stroke.StrokeBrush = line = comp.CreateColorBrush();
    edgeVisual = comp.CreateShapeVisual(); edgeVisual.Shapes.Add(stroke); body.Children.InsertAtTop(edgeVisual);

    var shadeRoot = comp.CreateContainerVisual(); shadeRoot.RelativeSizeAdjustment = Vector2.One; shadeTarget.Root = shadeRoot;
    shape = comp.CreateRoundedRectangleGeometry(); shape.CornerRadius = new Vector2(Radius * k, Radius * k);
    var fill = comp.CreateSpriteShape(shape); fill.FillBrush = comp.CreateColorBrush(Color.FromArgb(255, 0, 0, 0)); shapeVisual = comp.CreateShapeVisual(); shapeVisual.Shapes.Add(fill);
    surface = comp.CreateVisualSurface(); surface.SourceVisual = shapeVisual; var mask = comp.CreateSurfaceBrush(surface); mask.Stretch = CompositionStretch.None; mask.HorizontalAlignmentRatio = 0; mask.VerticalAlignmentRatio = 0;
    drop = comp.CreateDropShadow(); drop.Mask = mask; drop.BlurRadius = 28 * k; drop.Offset = new Vector3(0, 8 * k, 0); drop.Color = Color.FromArgb(255, 0, 0, 0);
    shadow = comp.CreateSpriteVisual(); shadow.Shadow = drop; shadow.RelativeOffsetAdjustment = new Vector3(.5f, 0, 0); shadeRoot.Children.InsertAtTop(shadow);

    web = new WebView2 { Dock = DockStyle.Fill, DefaultBackgroundColor = System.Drawing.Color.Transparent };
    Controls.Add(web); Gaze.Follow(this, web); settle.Interval = Glide + 20; settle.Tick += (s, e) => { settle.Stop(); Place(w, h); };
    held.Interval = 10; held.Tick += (s, e) => { foreach (var x in keys) if (GetAsyncKeyState(x) >= 0) { held.Stop(); Say("key up " + press.ElapsedMilliseconds); return; } };
    SystemEvents.UserPreferenceChanged += Changed;
    Bounds = new Rectangle(Away, Away, 10, 10); shade.Bounds = Bounds;
  }

  static readonly object gate = new object(); static readonly StreamWriter pipe = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false)) { AutoFlush = true, NewLine = "\n" };
  public static void Say(string line) { lock (gate) try { pipe.WriteLine(line); } catch (IOException) { Environment.Exit(0); } }
  int Px(double v) { return (int)Math.Round(v * k); }

  protected override async void OnShown(EventArgs e) {
    base.OnShown(e);
    try {
      await Local.Open(web, data, page, Heard, () => { Theme(); Say("ready"); });
    } catch (Exception x) { Console.Error.WriteLine(x.Message); Environment.Exit(2); }
    if (!RegisterHotKey(Handle, 1, mods | 0x4000, (uint)keys[0])) Say("shortcut taken");
  }

  void Heard(string json) {
    var size = Regex.Match(json, "^\\{\"w\":(\\d+),\"h\":(\\d+)\\}$");
    var tint = Regex.Match(json, "^\\{\"tint\":\"(#[0-9A-Fa-f]{6})\"\\}$");
    if (tint.Success) cursor.Tint(tint.Groups[1].Value);
    else if (size.Success) Resize(int.Parse(size.Groups[1].Value), int.Parse(size.Groups[2].Value));
    else if (json == "{\"focus\":true}") TakeFocus();
    else Say("page " + json);
  }

  // The window takes the larger size at once, the compositor moves the edges, then the window shrinks to fit.
  void Resize(int nw, int nh) {
    bool hidden = w == 0, hide = nw == 0 || nh == 0; settle.Stop();
    if (hide) { w = h = 0; Place(0, 0); GiveBack(); return; }
    int W = Math.Max(w, nw), H = Math.Max(h, nh); w = nw; h = nh;
    bool still = hidden || !Moves();
    if (still) { Edges(false); Place(w, h); } else { Place(Math.Max(W, (int)(boxW / k)), Math.Max(H, (int)(boxH / k))); Edges(true); settle.Start(); }
  }
  [DllImport("user32.dll")] static extern bool SystemParametersInfoW(uint a, uint b, out int c, uint d);
  static bool Animations() { int on; return !SystemParametersInfoW(0x1042, 0, out on, 0) || on != 0; }

  static bool Moves() { return SystemInformation.UIEffectsEnabled && Animations(); }

  void Edges(bool move) {
    float x = Px(w), y = Px(h);
    Go(clip, "Left", -x / 2, move); Go(clip, "Right", x / 2, move); Go(clip, "Bottom", y, move);
    Go(edge, "Size", new Vector2(x - 1, y - 1), move); Go(edge, "Offset", new Vector2(-x / 2 + .5f, .5f), move);
    Go(shape, "Size", new Vector2(x, y), move); Go(shape, "Offset", new Vector2(-x / 2, 0), move);
  }
  // No first keyframe: a new size during a move starts from wherever the edge is now.
  void Go(CompositionObject o, string name, float v, bool move) {
    if (!move) { o.StopAnimation(name); if (name == "Left") clip.Left = v; else if (name == "Right") clip.Right = v; else clip.Bottom = v; return; }
    var a = comp.CreateScalarKeyFrameAnimation(); a.InsertKeyFrame(1, v, ease); a.Duration = TimeSpan.FromMilliseconds(Glide); o.StartAnimation(name, a);
  }
  void Go(CompositionRoundedRectangleGeometry o, string name, Vector2 v, bool move) {
    if (!move) { o.StopAnimation(name); if (name == "Size") o.Size = v; else o.Offset = v; return; }
    var a = comp.CreateVector2KeyFrameAnimation(); a.InsertKeyFrame(1, v, ease); a.Duration = TimeSpan.FromMilliseconds(Glide); o.StartAnimation(name, a);
  }

  void Place(int cw, int ch) {
    if (cw == 0) { boxW = boxH = 0; SetWindowPos(Handle, new IntPtr(-1), Away, Away, 0, 0, 0x11); SetWindowPos(shade.Handle, new IntPtr(-1), Away, Away, 0, 0, 0x11); return; }
    var screen = Screen.PrimaryScreen.WorkingArea; int W = Px(cw) + Px(cw) % 2, H = Px(ch), x = screen.X + (screen.Width - W) / 2, y = screen.Y + Px(Top), m = Px(Margin); boxW = W; boxH = H;
    glass.Size = tint.Size = edgeVisual.Size = new Vector2(W, H); glass.Offset = tint.Offset = new Vector3(-W / 2, 0, 0);
    edgeVisual.Offset = Vector3.Zero; edgeVisual.Size = new Vector2(W, H);
    // A shape visual draws only inside its own box, so its box starts at the left edge and the shapes are moved back.
    edgeVisual.Offset = new Vector3(-W / 2, 0, 0); edgeVisual.Shapes[0].Offset = new Vector2(W / 2, 0);
    shapeVisual.Size = surface.SourceSize = shadow.Size = new Vector2(W, H); shapeVisual.Shapes[0].Offset = new Vector2(W / 2, 0); shadow.Offset = new Vector3(-W / 2, m, 0);
    SetWindowPos(Handle, new IntPtr(-1), x, y, W, H, 0x10);
    SetWindowPos(shade.Handle, Handle, x - m, y - m, W + 2 * m, H + 2 * m, 0x10);
  }

  // Glass is grey and 80% solid. With Windows transparency off it is fully solid.
  void Theme() {
    using (var r = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")) {
      bool dark = theme == "dark" || theme == "auto" && r != null && Equals(r.GetValue("AppsUseLightTheme", 1), 0), full = solid == "on" || solid == "auto" && r != null && Equals(r.GetValue("EnableTransparency", 1), 0);
      byte c = (byte)(dark ? 20 : 250); tint.Brush = comp.CreateColorBrush(Color.FromArgb((byte)(full ? 255 : 204), c, c, c)); glass.IsVisible = !full;
      line.Color = dark ? Color.FromArgb(52, 255, 255, 255) : Color.FromArgb(36, 0, 0, 0); drop.Opacity = dark ? .5f : .28f;
      if (web.CoreWebView2 != null) web.CoreWebView2.PostWebMessageAsJson("{\"dark\":" + (dark ? "true" : "false") + ",\"room\":" + (int)(Screen.PrimaryScreen.WorkingArea.Height / k - 2 * Top) + "}");
    }
  }
  void Changed(object s, UserPreferenceChangedEventArgs e) { if (IsHandleCreated) BeginInvoke((Action)(() => { Theme(); if (w > 0) Place(w, h); })); }

  void TakeFocus() {
    if (GetForegroundWindow() != Handle) before = GetForegroundWindow();
    SetLong(Handle, -20, new IntPtr(GetLong(Handle, -20).ToInt64() & ~(long)NoActivate)); SetForegroundWindow(Handle); web.Focus();
  }
  void GiveBack() {
    SetLong(Handle, -20, new IntPtr(GetLong(Handle, -20).ToInt64() | NoActivate));
    if (GetForegroundWindow() == Handle && before != IntPtr.Zero) SetForegroundWindow(before); before = IntPtr.Zero;
  }

  public void Do(string text) {
    if (text.StartsWith("page ")) { if (web.CoreWebView2 != null) web.CoreWebView2.PostWebMessageAsJson(text.Substring(5)); }
    else if (text == "focus") TakeFocus(); else if (text == "unfocus") GiveBack();
    else if (text.StartsWith("unseen ")) { uint a = text.EndsWith("on") ? 0x11u : 0; SetWindowDisplayAffinity(Handle, a); SetWindowDisplayAffinity(shade.Handle, a); } // left out of pictures of the screen
    else if (text.StartsWith("cursor ")) cursor.Do(text.Substring(7));
    else if (text.StartsWith("solid ")) { solid = text.Substring(6); Theme(); }
    else if (text.StartsWith("theme ")) { theme = text.Substring(6); Theme(); }
  }

  protected override void WndProc(ref Message m) {
    if (m.Msg == 0x312) { press.Restart(); Say("key down"); held.Start(); return; } // WM_HOTKEY has no key-up, so the timer looks for it
    if (m.Msg == 0x21 && (GetLong(Handle, -20).ToInt64() & NoActivate) != 0) { m.Result = new IntPtr(3); return; } // a click does not take focus
    if (m.Msg == 0x7E && w > 0) BeginInvoke((Action)(() => { k = GetDpiForWindow(Handle) / 96f; Theme(); Edges(false); Place(w, h); })); // screen changed
    base.WndProc(ref m);
  }
  public void Begin() { shade.Show(); Show(); }
}

static class P {
  [StructLayout(LayoutKind.Sequential)] struct DQ { public int size, thread, apartment; }
  [DllImport("CoreMessaging.dll")] static extern int CreateDispatcherQueueController(DQ o, out IntPtr c);
  [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr v);

  // Arguments: page address, folder for browser data, then shortcut modifiers and key, or "app" and the name of the message that opens it
  [STAThread] static int Main(string[] args) {
    SetProcessDpiAwarenessContext(new IntPtr(-4)); IntPtr q; Marshal.ThrowExceptionForHR(CreateDispatcherQueueController(new DQ { size = 12, thread = 2, apartment = 2 }, out q));
    Form window; Action<string> act;
    if (args[2] == "app") { Application.EnableVisualStyles(); var desk = new Desk(args[0], args[1], args[3]); desk.Show(); window = desk; act = desk.Do; }
    else { var panel = new Panel(args[0], args[1], uint.Parse(args[2]), uint.Parse(args[3])); panel.Begin(); window = panel; act = panel.Do; }
    new Thread(() => {
      var input = new StreamReader(Console.OpenStandardInput(), new UTF8Encoding(false)); string text;
      while ((text = input.ReadLine()) != null) { var t = text; window.BeginInvoke((Action)(() => act(t))); }
      Environment.Exit(0); // Python is gone
    }) { IsBackground = true }.Start();
    Application.Run(); return 0;
  }
}
