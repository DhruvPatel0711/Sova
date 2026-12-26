// Experiment 9b: the approved web pill on glass drawn by the Windows compositor:
// blurred desktop -> colour removed -> grey tint -> rounded corners, with WebView2 on top.
using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing; using System.IO; using System.Numerics;
using System.Runtime.InteropServices; using System.Text.RegularExpressions; using System.Threading; using System.Windows.Forms;
using Microsoft.Web.WebView2.WinForms;
using Windows.Graphics.Effects; using Windows.UI.Composition; using Windows.UI.Composition.Desktop;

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

class Host : Form {
  protected override CreateParams CreateParams { get { var c = base.CreateParams; c.ExStyle |= 0x08000000 | 0x80 | 0x00200000 | 8; return c; } } // no focus, no Alt+Tab, compositor only, on top
  protected override bool ShowWithoutActivation { get { return true; } }
  protected override void OnPaintBackground(PaintEventArgs e) { }
}
class Back : Host { protected override CreateParams CreateParams { get { var c = base.CreateParams; c.ExStyle &= ~0x00200000; return c; } } protected override void OnPaintBackground(PaintEventArgs e) { e.Graphics.Clear(BackColor); } }

static class P {
  [StructLayout(LayoutKind.Sequential)] struct DQ { public int size, thread, apartment; }
  [DllImport("CoreMessaging.dll")] static extern int CreateDispatcherQueueController(DQ o, out IntPtr c);
  [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h, int a, ref int v, int s);
  [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr v);
  [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int hh, uint f);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(Point p);
  [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint f);
  [DllImport("user32.dll")] static extern void mouse_event(uint f, int x, int y, int d, IntPtr e);

  static Host form; static WebView2 web; static float k; static int screen; static Compositor comp; static RectangleClip clip; static SpriteVisual glass, tint; static ContainerVisual root;
  static int w = 200, h = 44, wantW, wantH; static int sizes; static string said = "", outDir; static bool dark;
  static void Pump(int ms) { var t = Stopwatch.StartNew(); while (t.ElapsedMilliseconds < ms) { Application.DoEvents(); Thread.Sleep(2); } }
  static int Px(double v) { return (int)Math.Round(v * k); }
  static void Place(int cw, int ch) { SetWindowPos(form.Handle, new IntPtr(-1), (screen - Px(cw)) / 2, Px(24), Px(cw), Px(ch), 0x10); root.Size = glass.Size = tint.Size = new Vector2(Px(cw), Px(ch)); }
  static void Clip(double l, double r, double b) { clip.Left = (float)l; clip.Right = (float)r; clip.Bottom = (float)b; }
  static void Glide(int a, int b) { // the window takes the larger size, the compositor moves the edges, then the window shrinks to fit
    int W = Math.Max(w, a), H = Math.Max(h, b); Clip(Px((W - w) / 2.0), Px((W + w) / 2.0), Px(h)); Place(W, H);
    var ease = comp.CreateCubicBezierEasingFunction(new Vector2(.16f, 1), new Vector2(.3f, 1));
    foreach (var t in new[] { Tuple.Create("Left", (W - a) / 2.0), Tuple.Create("Right", (W + a) / 2.0), Tuple.Create("Bottom", (double)b) }) {
      var an = comp.CreateScalarKeyFrameAnimation(); an.InsertKeyFrame(1, Px(t.Item2), ease); an.Duration = TimeSpan.FromMilliseconds(280); clip.StartAnimation(t.Item1, an); }
    Pump(300); foreach (var n in new[] { "Left", "Right", "Bottom" }) clip.StopAnimation(n);
    w = a; h = b; Clip(0, Px(w), Px(h)); Place(w, h);
  }
  static void Show(string view) { int n = sizes; web.ExecuteScriptAsync("window.sova(" + view.Replace("}END", dark ? ",\"dark\":true}" : "}") + ")"); var t = Stopwatch.StartNew(); while (sizes == n && t.ElapsedMilliseconds < 1000) Pump(5); Pump(40); Console.WriteLine("new size after " + t.ElapsedMilliseconds + " ms: " + wantW + "x" + wantH); Glide(wantW, wantH); Pump(350); }
  static Bitmap Shoot(string name) { int p = 14; var r = form.Bounds; var b = new Bitmap(r.Width + 2 * p, r.Height + 2 * p); using (var g = Graphics.FromImage(b)) g.CopyFromScreen(r.X - p, r.Y - p, 0, 0, b.Size); b.Save(Path.Combine(outDir, (dark ? "dark_" : "light_") + name + ".png")); return b; }

  [STAThread] static int Main(string[] args) {
    dark = args[0] == "dark"; outDir = args[2]; Directory.CreateDirectory(outDir); SetProcessDpiAwarenessContext(new IntPtr(-4));
    IntPtr q; Console.WriteLine("queue " + CreateDispatcherQueueController(new DQ { size = 12, thread = 2, apartment = 2 }, out q));
    var focus = GetForegroundWindow(); screen = Screen.PrimaryScreen.Bounds.Width;
    form = new Host { FormBorderStyle = FormBorderStyle.None, StartPosition = FormStartPosition.Manual, ShowInTaskbar = false, Text = "SOVA glass test" };
    k = GetDpiForWindow(form.Handle) / 96f; int one = 1; Console.WriteLine("host backdrop " + DwmSetWindowAttribute(form.Handle, 17, ref one, 4));
    comp = new Compositor(); DesktopWindowTarget target; ((ICompositorDesktopInterop)(object)comp).CreateDesktopWindowTarget(form.Handle, false, out target);
    root = comp.CreateContainerVisual(); target.Root = root;
    var fx = comp.CreateEffectFactory(new Grey { Name = "grey", Source = new CompositionEffectSourceParameter("behind") }).CreateBrush(); fx.SetSourceParameter("behind", comp.CreateHostBackdropBrush());
    glass = comp.CreateSpriteVisual(); glass.Brush = fx; tint = comp.CreateSpriteVisual(); byte c = (byte)(dark ? 20 : 250); tint.Brush = comp.CreateColorBrush(Windows.UI.Color.FromArgb(204, c, c, c));
    root.Children.InsertAtBottom(glass); root.Children.InsertAtTop(tint);
    clip = comp.CreateRectangleClip(); var rad = new Vector2(22 * k, 22 * k); clip.TopLeftRadius = clip.TopRightRadius = clip.BottomLeftRadius = clip.BottomRightRadius = rad; root.Clip = clip;
    web = new WebView2 { Dock = DockStyle.Fill, DefaultBackgroundColor = Color.Transparent, CreationProperties = new CoreWebView2CreationProperties { UserDataFolder = Path.Combine(Path.GetTempPath(), "sova-glass-" + Guid.NewGuid()) } };
    web.WebMessageReceived += (s, e) => { var m = e.WebMessageAsJson; var z = Regex.Match(m, "\"w\":(\\d+),\"h\":(\\d+)"); if (z.Success) { wantW = int.Parse(z.Groups[1].Value); wantH = int.Parse(z.Groups[2].Value); sizes++; } else said = m; };
    form.Controls.Add(web); Clip(0, Px(w), Px(h)); Place(w, h); form.Show(); var t0 = Stopwatch.StartNew(); web.Source = new Uri(args[1]);
    while (sizes == 0 && t0.ElapsedMilliseconds < 15000) Pump(10); Console.WriteLine("page ready " + t0.ElapsedMilliseconds + " ms"); if (sizes == 0) return 1;
    string pill = "{\"mark\":\"listening\",\"line\":\"Sort last month's files by type\",\"stop\":true}END", card = "{\"mark\":\"idle\",\"line\":\"Needs you\",\"stop\":true,\"ask\":{\"title\":\"Move 14 files into 4 folders?\",\"yes\":\"Move files\",\"rows\":[{\"name\":\"INV-2041.pdf\",\"to\":\"Northwind Traders\"},{\"name\":\"scan_0093.pdf\",\"to\":\"Contoso\"},{\"name\":\"invoice(3).pdf\",\"to\":\"Fabrikam\"}]}}END";
    var back = new Back { FormBorderStyle = FormBorderStyle.None, StartPosition = FormStartPosition.Manual, ShowInTaskbar = false };
    Show(pill); Shoot("desktop_pill"); Console.WriteLine("focus kept " + (focus == GetForegroundWindow())); Show(card); Shoot("desktop_card");
    foreach (var col in new[] { Color.White, Color.Black, Color.Red, Color.Blue, Color.Lime }) { back.BackColor = col; SetWindowPos(back.Handle, new IntPtr(-1), (screen - Px(500)) / 2, 0, Px(500), Px(400), 0x50); back.Refresh(); Place(w, h); Pump(400); using (var b = Shoot(col.Name)) { var x = b.GetPixel(14 + Px(330), 14 + Px(62)); Console.WriteLine("behind " + col.Name + " -> " + x.R + "," + x.G + "," + x.B); } }
    back.Hide(); Pump(100);
    // One real click on this window's own Cancel button; skipped unless this window is what sits under the point.
    var spot = web.ExecuteScriptAsync("(()=>{const r=[...document.querySelectorAll('button')].find(b=>b.textContent=='Cancel').getBoundingClientRect();return Math.round(r.x+r.width/2)+','+Math.round(r.y+r.height/2)})()"); while (!spot.IsCompleted) Pump(5);
    var xy = spot.Result.Trim('"').Split(','); var pt = new Point(form.Left + Px(int.Parse(xy[0])), form.Top + Px(int.Parse(xy[1]))); var old = Cursor.Position; focus = GetForegroundWindow();
    if (GetAncestor(WindowFromPoint(pt), 2) == form.Handle) { Cursor.Position = pt; Pump(30); mouse_event(2, 0, 0, 0, IntPtr.Zero); mouse_event(4, 0, 0, 0, IntPtr.Zero); Pump(250); Cursor.Position = old; }
    Console.WriteLine("click reached page: " + said + ", focus kept " + (focus == GetForegroundWindow()));
    Show(pill); Shoot("back_to_pill"); form.Close(); return 0;
  }
}
