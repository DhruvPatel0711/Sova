// SOVA's own cursor: four corners around a pane of glass, beside the user's pointer. It flies to what SOVA uses and closes around it.
// It is only a drawing. Clicks and keys pass through it, it never takes focus, and it never presses anything.
// The same movement and lines as showcase/app/src/sova/cursors.ts, where the user chose it. Change both together.
using System; using System.Drawing; using System.Drawing.Drawing2D; using System.Drawing.Imaging; using System.Globalization; using System.Runtime.InteropServices; using System.Windows.Forms;

class Companion : Form {
  [StructLayout(LayoutKind.Sequential)] struct Pt { public int x, y; }
  [StructLayout(LayoutKind.Sequential)] struct Rc { public int left, top, right, bottom; }
  [StructLayout(LayoutKind.Sequential)] struct Info { public int size, w, h; public short planes, bits; public int compression, image, xppm, yppm, used, important; }
  [StructLayout(LayoutKind.Sequential)] struct Mon { public int size; public Rc all, work; public int flags; }
  [DllImport("user32.dll")] static extern bool GetCursorPos(out Pt p);
  [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr h);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern IntPtr GetShellWindow();
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out Rc r);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassNameW(IntPtr h, System.Text.StringBuilder s, int n);
  [DllImport("user32.dll")] static extern IntPtr MonitorFromWindow(IntPtr h, uint f);
  [DllImport("user32.dll")] static extern bool GetMonitorInfoW(IntPtr m, ref Mon i);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int hh, uint f);
  [DllImport("user32.dll")] static extern bool UpdateLayeredWindow(IntPtr h, IntPtr to, ref Pt at, ref Pt size, IntPtr from, ref Pt src, int key, ref int blend, int flags);
  [DllImport("shell32.dll")] static extern int SHQueryUserNotificationState(out int s);
  [DllImport("gdi32.dll")] static extern IntPtr CreateCompatibleDC(IntPtr dc);
  [DllImport("gdi32.dll")] static extern IntPtr SelectObject(IntPtr dc, IntPtr o);
  [DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr o);
  [DllImport("gdi32.dll")] static extern IntPtr CreateDIBSection(IntPtr dc, ref Info i, uint u, out IntPtr bits, IntPtr s, uint o);

  class Corner { public double x, y, vx, vy; public int sx, sy; }
  const int Fast = 15, Calm = 50, Pad = 24; const double RestX = 30, RestY = 24;
  static readonly Color Own = Color.FromArgb(0x0E, 0xA5, 0xE9); // Grey keeps this blue, and shows less of it
  readonly System.Windows.Forms.Timer clock = new System.Windows.Forms.Timer { Interval = Fast };
  readonly System.Diagnostics.Stopwatch time = System.Diagnostics.Stopwatch.StartNew();
  readonly Func<bool> moves; readonly Corner[] four = new Corner[4]; readonly IntPtr dc = CreateCompatibleDC(IntPtr.Zero);
  IntPtr dib; Bitmap sheet; int sheetW, sheetH;
  double k = 1, t, x, y, fromX, fromY, began, press, wide, spin, turn, stirred, looked = -9; RectangleF goal; bool aimed, landed = true, ready, on, working, blocked, shown;
  Color tint = Own;

  /// `moves`: may things move, or does Windows say no animations?
  public Companion(Func<bool> moves) {
    this.moves = moves; Text = "SOVA cursor"; FormBorderStyle = FormBorderStyle.None; ShowInTaskbar = false; StartPosition = FormStartPosition.Manual; Bounds = new Rectangle(-32000, -32000, 1, 1);
    for (int i = 0; i < 4; i++) four[i] = new Corner { sx = i == 0 || i == 3 ? -1 : 1, sy = i < 2 ? -1 : 1 };
    clock.Tick += (s, e) => { try { Step(); } catch (ExternalException) { } }; // a frame that Windows could not draw, for example while the screen is locked
  }
  protected override CreateParams CreateParams { get { var c = base.CreateParams; c.ExStyle |= 0x80000 | 0x20 | 0x08000000 | 0x80 | 8; return c; } } // layered, clicks pass through, never active, not in Alt+Tab, on top
  protected override bool ShowWithoutActivation { get { return true; } }

  // on | off | work on | work off | go LEFT TOP RIGHT BOTTOM | press | home
  public void Do(string text) {
    var p = text.Split(' ');
    if (p[0] == "on" || p[0] == "off") { on = p[0] == "on"; if (on) { Show(); ready = false; looked = -9; clock.Start(); } else { clock.Stop(); aimed = false; shown = false; Hide(); } }
    else if (p[0] == "work") working = p[1] == "on";
    else if (p[0] == "press") press = 1;
    else if (p[0] == "home") aimed = false;
    else if (p[0] == "go" && p.Length == 5) {
      if (!on || blocked) { Panel.Say("cursor there"); return; } // nobody waits for what is not drawn
      double l = Num(p[1]) / k, u = Num(p[2]) / k, w = Num(p[3]) / k - l, h = Num(p[4]) / k - u;
      goal = new RectangleF((float)l, (float)u, (float)Clamp(w, 8, 620), (float)Clamp(h, 8, 320)); // of something very large only the start, where the text begins
      aimed = true; landed = false; fromX = x; fromY = y; began = time.Elapsed.TotalSeconds; SetWindowPos(Handle, new IntPtr(-1), 0, 0, 0, 0, 0x13);
    }
    stirred = time.Elapsed.TotalSeconds; clock.Interval = Fast;
  }
  static double Num(string s) { return double.Parse(s, CultureInfo.InvariantCulture); }
  public void Tint(string hex) { tint = ColorTranslator.FromHtml(hex); }
  static double Clamp(double v, double a, double b) { return Math.Max(a, Math.Min(b, v)); }

  // Over a full screen film, talk or game nothing may be drawn.
  static bool FullScreen() {
    int state; if (SHQueryUserNotificationState(out state) == 0 && (state == 3 || state == 4)) return true;
    var h = GetForegroundWindow(); Rc r; if (h == IntPtr.Zero || h == GetShellWindow() || !GetWindowRect(h, out r)) return false;
    var name = new System.Text.StringBuilder(64); GetClassNameW(h, name, 64); if (name.ToString() == "WorkerW" || name.ToString() == "Progman") return false;
    var m = new Mon { size = 40 }; return GetMonitorInfoW(MonitorFromWindow(h, 2), ref m) && r.left <= m.all.left && r.top <= m.all.top && r.right >= m.all.right && r.bottom >= m.all.bottom;
  }

  void Step() {
    double now = time.Elapsed.TotalSeconds, dt = Clamp(now - t, .001, .034); t = now;
    if (now - looked > .5) {
      looked = now; k = GetDpiForWindow(Handle) / 96.0; blocked = FullScreen();
      if (blocked) { if (shown) { shown = false; Hide(); } if (aimed && !landed) Land(); return; }
      if (!shown) { shown = true; Show(); SetWindowPos(Handle, new IntPtr(-1), 0, 0, 0, 0, 0x13); }
    }
    if (blocked) return;
    Pt at; if (!GetCursorPos(out at)) return; // the screen is locked
    bool still = !moves(); var screen = Screen.FromPoint(new Point(at.x, at.y)).Bounds; double px = at.x / k, py = at.y / k;
    double bx = px + (px + RestX > screen.Right / k - 20 ? -RestX : RestX), by = py + (py + RestY > screen.Bottom / k - 20 ? -RestY : RestY), wasX = x, wasY = y;
    if (!ready) { x = bx; y = by; foreach (var c in four) { c.x = x; c.y = y; c.vx = c.vy = 0; } ready = true; }
    if (aimed) {
      double toX = goal.X + Math.Min(goal.Width - 4, 170), toY = goal.Bottom - 6, far = Math.Sqrt((toX - fromX) * (toX - fromX) + (toY - fromY) * (toY - fromY));
      double u = still ? 1 : Clamp((now - began) / Clamp(far / 700, .42, .85), 0, 1), e = u < .5 ? 4 * u * u * u : 1 - Math.Pow(-2 * u + 2, 3) / 2;
      x = On(e, fromX, toX, 0); y = On(e, fromY, toY, Math.Min(far * .2, 80));
      if (u == 1 && !landed) Land();
    } else { double soft = still ? 1 : 1 - Math.Exp(-dt * 7); x += (bx - x) * soft; y += (by - y) * soft; }
    press = Math.Max(0, press - dt / .42);
    if (aimed || working || press > 0 || Math.Abs(x - wasX) + Math.Abs(y - wasY) > .2) stirred = now;
    clock.Interval = now - stirred > 1 ? Calm : Fast; // resting beside a still pointer needs few frames
    Corners(dt, still); Draw();
  }
  void Land() { landed = true; Panel.Say("cursor there"); }
  static double On(double e, double a, double c, double up) { return (1 - e) * (1 - e) * a + 2 * (1 - e) * e * ((a + c) / 2 - up) + e * e * c; }
  double Bump { get { return Math.Sin(Math.PI * press); } }

  void Corners(double dt, bool still) {
    double quarter = Math.PI / 2, near = Math.Round(spin / quarter) * quarter; // around a box the corners stand straight
    wide = still ? (aimed ? 1 : 0) : wide + ((aimed ? 1 : 0) - wide) * (1 - Math.Exp(-dt * 9));
    spin = aimed || !working ? spin + (near - spin) * (1 - Math.Exp(-dt * 14)) : spin + dt * 1.5;
    turn = still ? 0 : aimed ? spin - near : spin % quarter; double cs = Math.Cos(turn), sn = Math.Sin(turn), inside = 7 - 6 * Bump, open = 10.5 + (still ? 0 : Math.Sin(t * 2.2) * 1.5);
    for (int i = 0; i < 4; i++) {
      var c = four[i]; double toX, toY;
      if (aimed) { toX = goal.X + goal.Width / 2 + c.sx * (goal.Width / 2 + inside); toY = goal.Y + goal.Height / 2 + c.sy * (goal.Height / 2 + inside); }
      else { toX = x + (c.sx * cs - c.sy * sn) * open; toY = y + (c.sx * sn + c.sy * cs) * open; }
      if (still) { c.x = toX; c.y = toY; continue; }
      for (int n = 0; n < 2; n++) { // two half steps keep the springs calm when a frame comes late
        c.vx += ((toX - c.x) * (300 - i * 35) - c.vx * 25) * dt / 2; c.vy += ((toY - c.y) * (300 - i * 35) - c.vy * 25) * dt / 2; c.x += c.vx * dt / 2; c.y += c.vy * dt / 2;
      }
    }
  }

  void Draw() {
    double l = 1e9, u = 1e9, r = -1e9, b = -1e9; foreach (var c in four) { l = Math.Min(l, c.x); r = Math.Max(r, c.x); u = Math.Min(u, c.y); b = Math.Max(b, c.y); }
    var at = new Pt { x = (int)Math.Floor((l - Pad) * k), y = (int)Math.Floor((u - Pad) * k) }; int w = (int)Math.Ceiling((r - l + 2 * Pad) * k) + 1, h = (int)Math.Ceiling((b - u + 2 * Pad) * k) + 1;
    if (w > 6000 || h > 4000) return;
    if (sheet == null || w > sheetW || h > sheetH) Sheet(Math.Max(w, sheetW), Math.Max(h, sheetH));
    using (var g = Graphics.FromImage(sheet)) {
      g.SetClip(new Rectangle(0, 0, w, h)); g.Clear(Color.Transparent); g.SmoothingMode = SmoothingMode.AntiAlias; g.PixelOffsetMode = PixelOffsetMode.HighQuality;
      g.TranslateTransform(-at.x, -at.y); g.ScaleTransform((float)k, (float)k);
      using (var pane = Pane(5)) {
        g.TranslateTransform(0, 2); foreach (var size in new[] { 9f, 6f, 3f }) using (var soft = new Pen(Color.FromArgb(9, 0, 0, 0), size) { LineJoin = LineJoin.Round }) g.DrawPath(soft, pane);
        g.TranslateTransform(0, -2);
        using (var white = new SolidBrush(Color.FromArgb(77, 255, 255, 255))) g.FillPath(white, pane);
        double a = (tint.ToArgb() == Own.ToArgb() ? .16 : .34) + Bump * .3; using (var glass = new SolidBrush(Color.FromArgb((int)(a * 255), tint))) g.FillPath(glass, pane);
        using (var rim = new Pen(Color.FromArgb(178, 255, 255, 255), 1)) g.DrawPath(rim, pane);
      }
      foreach (var c in four) {
        var was = g.Save(); g.TranslateTransform((float)c.x, (float)c.y); g.RotateTransform((float)(turn * 180 / Math.PI));
        using (var bend = Bend(c, (float)(5 + wide * 5), 4.5f)) {
          using (var white = Line(Color.White, 4.8f)) g.DrawPath(white, bend); using (var ink = Line(Color.FromArgb(0x16, 0x16, 0x16), 2.6f)) g.DrawPath(ink, bend);
        }
        g.Restore(was);
      }
    }
    var full = new Pt { x = w, y = h }; var zero = new Pt(); int blend = 0x01FF0000; UpdateLayeredWindow(Handle, IntPtr.Zero, ref at, ref full, dc, ref zero, 0, ref blend, 2);
  }
  static Pen Line(Color c, float w) { return new Pen(c, w) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round }; }

  // The outline of the glass. A corner is never rounded further than half of its side, or lines shoot out when the corners squeeze together in flight.
  GraphicsPath Pane(double r) {
    var p = new GraphicsPath(); PointF first = PointF.Empty, last = PointF.Empty;
    for (int i = 0; i < 4; i++) {
      PointF a = Along(four[i], four[(i + 3) % 4], r), b = Along(four[i], four[(i + 1) % 4], r), c = new PointF((float)four[i].x, (float)four[i].y);
      if (i > 0) p.AddLine(last, a); else first = a;
      p.AddBezier(a, new PointF(a.X + (c.X - a.X) * 2 / 3, a.Y + (c.Y - a.Y) * 2 / 3), new PointF(b.X + (c.X - b.X) * 2 / 3, b.Y + (c.Y - b.Y) * 2 / 3), b); last = b;
    }
    p.CloseFigure(); return p;
  }
  static PointF Along(Corner from, Corner to, double r) { double dx = to.x - from.x, dy = to.y - from.y, d = Math.Sqrt(dx * dx + dy * dy), s = d < .01 ? 0 : Math.Min(r, d / 2) / d; return new PointF((float)(from.x + dx * s), (float)(from.y + dy * s)); }
  // One corner: an arm to the side, a bend, an arm up or down.
  static GraphicsPath Bend(Corner c, float a, float r) {
    var p = new GraphicsPath(); float q = r * .4477f; p.AddLine(-c.sx * a, 0, -c.sx * r, 0); p.AddBezier(-c.sx * r, 0, -c.sx * q, 0, 0, -c.sy * q, 0, -c.sy * r); p.AddLine(0, -c.sy * r, 0, -c.sy * a); return p;
  }

  void Sheet(int w, int h) {
    if (sheet != null) sheet.Dispose();
    IntPtr bits; var i = new Info { size = 40, w = w, h = -h, planes = 1, bits = 32 }; var made = CreateDIBSection(IntPtr.Zero, ref i, 0, out bits, IntPtr.Zero, 0);
    if (made == IntPtr.Zero) throw new ExternalException("no memory for the cursor");
    SelectObject(dc, made); if (dib != IntPtr.Zero) DeleteObject(dib); dib = made; sheetW = w; sheetH = h; sheet = new Bitmap(w, h, w * 4, PixelFormat.Format32bppPArgb, bits);
  }
}
