// SOVA's own cursor: four corners around a pane of glass, beside the user's pointer. It flies to what SOVA uses. Around a field it closes,
// for a button the corners join into an arrow that points at it, and while SOVA thinks they draw together and open again.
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
  double k = 1, t, x, y, fromX, fromY, began, press, wide, spin, turn, arrow, beat, swung, deep, stirred, looked = -9; RectangleF goal; bool aimed, button, landed = true, ready, on, working, blocked, shown;
  Color tint = Own;

  /// `moves`: may things move, or does Windows say no animations?
  public Companion(Func<bool> moves) {
    this.moves = moves; Text = "SOVA cursor"; FormBorderStyle = FormBorderStyle.None; ShowInTaskbar = false; StartPosition = FormStartPosition.Manual; Bounds = new Rectangle(-32000, -32000, 1, 1);
    for (int i = 0; i < 4; i++) four[i] = new Corner { sx = i == 0 || i == 3 ? -1 : 1, sy = i < 2 ? -1 : 1 };
    clock.Tick += (s, e) => { try { Step(); } catch (ExternalException) { } }; // a frame that Windows could not draw, for example while the screen is locked
  }
  protected override CreateParams CreateParams { get { var c = base.CreateParams; c.ExStyle |= 0x80000 | 0x20 | 0x08000000 | 0x80 | 8; return c; } } // layered, clicks pass through, never active, not in Alt+Tab, on top
  protected override bool ShowWithoutActivation { get { return true; } }

  // on | off | work on | work off | go LEFT TOP RIGHT BOTTOM (a field) | click LEFT TOP RIGHT BOTTOM (a button) | press | home
  public void Do(string text) {
    var p = text.Split(' ');
    if (p[0] == "on" || p[0] == "off") { on = p[0] == "on"; if (on) { Show(); ready = false; looked = -9; clock.Start(); } else { clock.Stop(); aimed = false; shown = false; Hide(); } }
    else if (p[0] == "work") working = p[1] == "on";
    else if (p[0] == "press") press = 1;
    else if (p[0] == "home") aimed = false;
    else if ((p[0] == "go" || p[0] == "click") && p.Length == 5) {
      if (!on || blocked) { Panel.Say("cursor there"); return; } // nobody waits for what is not drawn
      double l = Num(p[1]) / k, u = Num(p[2]) / k, w = Num(p[3]) / k - l, h = Num(p[4]) / k - u;
      goal = new RectangleF((float)l, (float)u, (float)Clamp(w, 8, 620), (float)Clamp(h, 8, 320)); // of something very large only the start, where the text begins
      aimed = true; button = p[0] == "click"; landed = false; fromX = x; fromY = y; began = time.Elapsed.TotalSeconds; SetWindowPos(Handle, new IntPtr(-1), 0, 0, 0, 0, 0x13);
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
      double toX = button ? goal.X + goal.Width / 2 + Math.Min(goal.Width * .2, 24) : goal.X + Math.Min(goal.Width - 4, 170), toY = button ? goal.Y + goal.Height * .55 : goal.Bottom - 6, far = Math.Sqrt((toX - fromX) * (toX - fromX) + (toY - fromY) * (toY - fromY));
      double u = still ? 1 : Clamp((now - began) / Clamp(far / 700, .42, .85), 0, 1), e = u < .5 ? 4 * u * u * u : 1 - Math.Pow(-2 * u + 2, 3) / 2;
      x = On(e, fromX, toX, 0); y = On(e, fromY, toY, Math.Min(far * .2, 80));
      if (u == 1 && !landed) Land();
    } else { double soft = still ? 1 : 1 - Math.Exp(-dt * 7); x += (bx - x) * soft; y += (by - y) * soft; }
    press = Math.Max(0, press - dt / .42);
    if (aimed || working || press > 0 || Math.Abs(x - wasX) + Math.Abs(y - wasY) > .2) stirred = now;
    clock.Interval = now - stirred > 1 ? Calm : Fast; // resting beside a still pointer needs few frames
    Corners(dt, still, x - wasX, y - wasY); Draw();
  }
  void Land() { landed = true; Panel.Say("cursor there"); }
  static double On(double e, double a, double c, double up) { return (1 - e) * (1 - e) * a + 2 * (1 - e) * e * ((a + c) / 2 - up) + e * e * c; }
  double Bump { get { return Math.Sin(Math.PI * press); } }

  // Where the corners go for the arrow: the tip, one wing, the notch, the other wing.
  static readonly double[] ArrowX = { 0, 25, 13.4, 9 }, ArrowY = { 0, 9, 13.4, 25 };
  static double Mix(double a, double b, double u) { return a + (b - a) * u; }

  void Corners(double dt, bool still, double movedX, double movedY) {
    double quarter = Math.PI / 2, soft = 1 - Math.Exp(-dt * 14), into = aimed && button ? 1 : 0, around = aimed && !button ? 1 : 0; bool thinks = working && !aimed && !still;
    arrow = still ? into : Mix(arrow, into, 1 - Math.Exp(-dt * 13)); wide = still ? around : Mix(wide, around, 1 - Math.Exp(-dt * 9));
    // Thinking is a deeper breath: the corners draw in until they touch, and open again a quarter further round.
    if (thinks) { if (beat == 0) swung = 0; beat += dt / 1.9; } else beat = 0;
    double part = beat % 1, drawn = (1 - Math.Cos(2 * Math.PI * part)) / 2, half = Clamp((part - .3) / .5, 0, 1); deep = Mix(deep, drawn, soft);
    spin = thinks ? swung + quarter * (Math.Floor(beat) + half * half * (3 - 2 * half)) : Mix(spin, 0, soft);
    int on = (int)Math.Round(spin / quarter);
    if (on != 0) { // past half a quarter each corner takes over the place of the next one. All four look the same, so nobody sees it, and nothing has to turn back
      var was = new double[4][]; for (int i = 0; i < 4; i++) was[i] = new[] { four[i].x, four[i].y, four[i].vx, four[i].vy };
      for (int i = 0; i < 4; i++) { var c = four[(i + on) % 4]; c.x = was[i][0]; c.y = was[i][1]; c.vx = was[i][2]; c.vy = was[i][3]; }
      spin -= on * quarter; swung -= on * quarter;
    }
    turn = still ? 0 : spin; double cs = Math.Cos(turn), sn = Math.Sin(turn), wave = still ? 0 : Math.Sin(t * 2.2);
    double inside = 7 - 6 * Bump, open = 10.5 + wave * 1.5 * (1 - deep) - 4.2 * drawn, big = (1 + wave * .05) * (1 - Bump * .2);
    for (int i = 0; i < 4; i++) {
      var c = four[i]; double toX, toY;
      if (aimed && button) { toX = x + ArrowX[i] * big; toY = y + ArrowY[i] * big; }
      else if (aimed) { toX = goal.X + goal.Width / 2 + c.sx * (goal.Width / 2 + inside); toY = goal.Y + goal.Height / 2 + c.sy * (goal.Height / 2 + inside); }
      else { toX = x + (c.sx * cs - c.sy * sn) * open; toY = y + (c.sx * sn + c.sy * cs) * open; }
      if (still) { c.x = toX; c.y = toY; continue; }
      c.x += movedX * arrow; c.y += movedY * arrow; // the arrow flies in one piece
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
      using (var pane = Pane(Mix(5, 2.2, arrow))) {
        g.TranslateTransform(0, 2); foreach (var size in new[] { 9f, 6f, 3f }) using (var soft = new Pen(Color.FromArgb(9, 0, 0, 0), size) { LineJoin = LineJoin.Round }) g.DrawPath(soft, pane);
        g.TranslateTransform(0, -2);
        using (var white = new SolidBrush(Color.FromArgb(77, 255, 255, 255))) g.FillPath(white, pane);
        double a = (tint.ToArgb() == Own.ToArgb() ? .16 : .34) + Bump * .3 + arrow * .3 + deep * .3; using (var glass = new SolidBrush(Color.FromArgb((int)(Math.Min(a, .9) * 255), tint))) g.FillPath(glass, pane);
        using (var rim = new Pen(Color.FromArgb(178, 255, 255, 255), 1)) g.DrawPath(rim, pane);
      }
      foreach (var pen in new[] { Line(Color.White, 4.8f), Line(Color.FromArgb(0x16, 0x16, 0x16), 2.6f) }) // all rims first, or one would cut the next corner
        using (pen) for (int i = 0; i < 4; i++) using (var bend = Bend(i, 5 + wide * 5)) g.DrawPath(pen, bend);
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
  // One corner: an arm, a bend, an arm. Loose corners keep their arms level and upright. In the arrow each arm reaches for its neighbour, until they meet.
  GraphicsPath Bend(int i, double arm) {
    var c = four[i]; double r = Mix(4.5, i == 0 ? 1.6 : 2.2, arrow); var p = new GraphicsPath();
    PointF a = Arm(c, four[i ^ 1], -c.sx, 0), b = Arm(c, four[3 - i], 0, -c.sy); double la = Reach(c, four[i ^ 1], arm, r), lb = Reach(c, four[3 - i], arm, r), q = r * .4477;
    p.AddLine(On(c, a, la), On(c, a, r)); p.AddBezier(On(c, a, r), On(c, a, q), On(c, b, q), On(c, b, r)); p.AddLine(On(c, b, r), On(c, b, lb)); return p;
  }
  static PointF On(Corner c, PointF way, double far) { return new PointF((float)(c.x + way.X * far), (float)(c.y + way.Y * far)); }
  static double Away(Corner c, Corner n) { double d = Math.Sqrt((n.x - c.x) * (n.x - c.x) + (n.y - c.y) * (n.y - c.y)); return d < .01 ? 1 : d; }
  double Reach(Corner c, Corner n, double arm, double r) { return Math.Max(r, Mix(arm, Away(c, n) / 2, arrow)); }
  PointF Arm(Corner c, Corner n, double wayX, double wayY) {
    double cs = Math.Cos(turn), sn = Math.Sin(turn), d = Away(c, n), ax = Mix(wayX * cs - wayY * sn, (n.x - c.x) / d, arrow), ay = Mix(wayX * sn + wayY * cs, (n.y - c.y) / d, arrow), l = Math.Sqrt(ax * ax + ay * ay);
    return l < .01 ? new PointF((float)wayX, (float)wayY) : new PointF((float)(ax / l), (float)(ay / l));
  }

  void Sheet(int w, int h) {
    if (sheet != null) sheet.Dispose();
    IntPtr bits; var i = new Info { size = 40, w = w, h = -h, planes = 1, bits = 32 }; var made = CreateDIBSection(IntPtr.Zero, ref i, 0, out bits, IntPtr.Zero, 0);
    if (made == IntPtr.Zero) throw new ExternalException("no memory for the cursor");
    SelectObject(dc, made); if (dib != IntPtr.Zero) DeleteObject(dib); dib = made; sheetW = w; sheetH = h; sheet = new Bitmap(w, h, w * 4, PixelFormat.Format32bppPArgb, bits);
  }
}
