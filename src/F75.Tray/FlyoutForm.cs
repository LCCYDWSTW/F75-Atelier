// F75.Tray — R5 托盘浮窗：严格按 V0.3 F75_Tray.html 的深色设计还原
// 全部自绘，不使用 WinForms 默认白色控件
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace F75.Tray
{
    public sealed class FlyoutForm : Form
    {
        // ---- 事件
        public event Action<bool> PowerToggled;
        public event Action<string> ColorPicked;
        public event Action<int> BrightnessChanged;
        public event Action<int> SpeedChanged;
        public event Action<string> ModeChanged;
        public event Action PresetApplied;
        public event Action OpenPanelRequested;
        public event Action QuitRequested;
        public event Action SettingsRequested;

        // ---- V0.3 配色
        static readonly Color Bg = Color.FromArgb(0x24, 0x25, 0x26);
        static readonly Color Head = Color.FromArgb(0x29, 0x2A, 0x2B);
        static readonly Color Border = Color.FromArgb(0x4B, 0x4C, 0x4F);
        static readonly Color Divider = Color.FromArgb(0x38, 0x39, 0x3B);
        static readonly Color Track = Color.FromArgb(0x53, 0x57, 0x5B);
        static readonly Color Accent = Color.FromArgb(0xB7, 0xE4, 0xE5);
        static readonly Color Dot = Color.FromArgb(0x74, 0xC8, 0xCD);
        static readonly Color Muted = Color.FromArgb(0xA3, 0xA7, 0xAA);
        static readonly Color Text = Color.FromArgb(0xEE, 0xEE, 0xEE);

        const int W = 354;
        const int Pad = 18;

        // ---- 状态
        bool _power = true;
        string _color = "#64cbdc";
        int _brightness = 6;      // 0..9
        int _speed = 2;           // 0..4
        string _mode = "solid";
        bool _connected;
        string _status = "正在连接…";
        string _feedback = "";
        DateTime _feedbackAt;

        static readonly string[] Palette = { "#ffffff", "#64cbdc", "#b69aff", "#f5a5bd", "#f7c27f", "#84d6b5" };
        static readonly string[][] Modes = {
            new[]{ "solid", "常亮" }, new[]{ "breathe", "呼吸" }, new[]{ "rainbow", "彩虹" },
            new[]{ "wave", "波浪" }, new[]{ "stars", "星光" }
        };
        static readonly string[][] Quick = {
            new[]{ "#64cbdc", "冰川蓝" }, new[]{ "#b69aff", "暮光紫" }, new[]{ "#84d6b5", "薄荷绿" }
        };

        // ---- 布局矩形（构造函数里算好）
        Rectangle _rClose, _rSwitch, _rBright, _rSpeed, _rModeBtn, _rStripSwitch, _rApply, _rOpen, _rOff;
        readonly List<Rectangle> _rDots = new List<Rectangle>();
        readonly List<Rectangle> _rModes = new List<Rectangle>();
        readonly List<Rectangle> _rQuick = new List<Rectangle>();
        int _dragSlider;   // 1=亮度 2=速度

        public FlyoutForm()
        {
            FormBorderStyle = FormBorderStyle.None;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.Manual;
            AutoScaleMode = AutoScaleMode.None;
            BackColor = Bg;
            DoubleBuffered = true;
            ClientSize = new Size(W, 508);
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
            BuildLayout();
            MouseDown += OnDown;
            MouseMove += OnMove;
            MouseUp += OnUp;
        }

        void BuildLayout()
        {
            int y = 62;
            _rClose = new Rectangle(W - 38, 18, 24, 24);
            _rSwitch = new Rectangle(W - Pad - 40, y + 10, 40, 22);
            y += 44;
            _rBright = new Rectangle(Pad + 54, y, W - Pad * 2 - 54 - 46, 20);
            y += 34;
            _rSpeed = new Rectangle(Pad + 54, y, W - Pad * 2 - 54 - 46, 20);
            y += 40;

            // 灯效按钮
            _rModes.Clear();
            int bx = Pad + 54, by = y;
            for (int i = 0; i < Modes.Length; i++)
            {
                var r = new Rectangle(bx, by, 50, 24);
                _rModes.Add(r);
                bx += 54;
                if (i == 2) { bx = Pad + 54; by += 28; }
            }
            _rModeBtn = new Rectangle(Pad, y, 50, 60);
            y = by + 40;

            // 颜色点
            _rDots.Clear();
            int cx = Pad;
            for (int i = 0; i < Palette.Length; i++)
            {
                _rDots.Add(new Rectangle(cx, y, 22, 22));
                cx += 26;
            }
            y += 30;
            // 当前配色条
            y += 26;

            // 竖条灯段
            y += 8;
            _rStripSwitch = new Rectangle(W - Pad - 40, y + 4, 40, 22);
            y += 62;

            // 快捷配色
            _rQuick.Clear();
            _rOff = new Rectangle(W - Pad - 66, y, 66, 24);
            int qx = Pad, qy = y + 32;
            for (int i = 0; i < Quick.Length; i++)
            {
                _rQuick.Add(new Rectangle(qx, qy, 100, 26));
                qx += 106;
            }

            // footer
            _rOpen = new Rectangle(Pad, ClientSize.Height - 56, 200, 30);
            _rApply = new Rectangle(W - Pad - 82, ClientSize.Height - 56, 82, 30);
        }

        // ---------------------------------------------------------------- 绘制
        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
            g.Clear(Bg);

            // 头部
            using (var b = new SolidBrush(Head)) g.FillRectangle(b, 0, 0, W, 54);
            using (var pen = new Pen(Accent, 1.6f))
            {
                var kb = new Rectangle(Pad, 20, 20, 14);
                DrawRound(g, pen, kb, 3);
                using (var b = new SolidBrush(Accent))
                {
                    for (int i = 0; i < 3; i++) g.FillRectangle(b, kb.X + 3 + i * 5, kb.Y + 3, 3, 2);
                    g.FillRectangle(b, kb.X + 3, kb.Y + 8, 14, 2);
                }
            }
            using (var f = new Font("Microsoft YaHei UI", 11f, FontStyle.Bold))
                DrawText(g, "AULA F75", Text, f, Pad + 30, 10);
            using (var br = new SolidBrush(_connected ? Dot : Color.FromArgb(0xC9, 0x9A, 0x4A)))
                g.FillEllipse(br, Pad + 30, 36, 7, 7);
            using (var f = new Font("Microsoft YaHei UI", 8f))
                DrawText(g, _status, Muted, f, Pad + 42, 32);
            using (var f = new Font("Microsoft YaHei UI", 12f))
                DrawText(g, "×", Muted, f, _rClose.X + 6, _rClose.Y + 2);

            int y = 54;
            y = Section(g, y, "按键背光", _rSwitch, true);

            // 亮度
            Slider(g, "亮度", _brightness, 9, _rBright, true);
            Slider(g, "速度", _speed, 4, _rSpeed, false);

            // 灯效
            using (var f = new Font("Microsoft YaHei UI", 8.5f))
            {
                DrawText(g, "灯效", Muted, f, Pad, _rModeBtn.Y + 4);
                for (int i = 0; i < Modes.Length; i++)
                {
                    bool on = Modes[i][0] == _mode;
                    Pill(g, _rModes[i], Modes[i][1], on, 8.5f);
                }
            }

            // 颜色
            using (var f = new Font("Microsoft YaHei UI", 8.5f))
                DrawText(g, "颜色", Muted, f, Pad, _rDots[0].Y - 18);
            for (int i = 0; i < Palette.Length; i++)
            {
                var c = ColorTranslator.FromHtml(Palette[i]);
                using (var b = new SolidBrush(c))
                    g.FillEllipse(b, _rDots[i]);
                if (string.Equals(Palette[i], _color, StringComparison.OrdinalIgnoreCase))
                {
                    using (var p = new Pen(Accent, 2f))
                        g.DrawEllipse(p, _rDots[i].X - 2, _rDots[i].Y - 2, _rDots[i].Width + 4, _rDots[i].Height + 4);
                }
            }
            // 自定义颜色按钮
            var custom = new Rectangle(_rDots[_rDots.Count - 1].Right + 8, _rDots[0].Y, 80, 22);
            Pill(g, custom, "自定义…", false, 8f);

            // 当前配色条
            int by2 = _rDots[0].Y + 34;
            using (var f = new Font("Microsoft YaHei UI", 8f))
                DrawText(g, "当前配色", Muted, f, Pad, by2 - 2);
            var cur = ColorTranslator.FromHtml(_color);
            for (int i = 0; i < 8; i++)
            {
                double k = _power ? (_brightness / 9.0) : 0;
                var c = _mode == "rainbow"
                    ? HsvColor(i * 0.125)
                    : Color.FromArgb((int)(cur.R * k), (int)(cur.G * k), (int)(cur.B * k));
                using (var b = new SolidBrush(k > 0 ? c : Color.FromArgb(0x44, 0x45, 0x47)))
                    g.FillRectangle(b, Pad + 62 + i * 18, by2 - 4, 12, 14);
            }

            // 竖条灯段
            y = _rStripSwitch.Y - 12;
            using (var p = new Pen(Divider)) g.DrawLine(p, 0, y, W, y);
            using (var b = new SolidBrush(Color.FromArgb(0xE8, 0xB6, 0x6C)))
                g.FillRectangle(b, Pad, y + 14, 4, 20);
            using (var f = new Font("Microsoft YaHei UI", 10f))
                DrawText(g, "Esc 旁竖条灯", Color.FromArgb(0x6E, 0x70, 0x72), f, Pad + 12, y + 10);
            using (var f = new Font("Microsoft YaHei UI", 8f))
                DrawText(g, "独立区域 · 待实测 · 已禁用", Muted, f, Pad + 12, y + 30);
            Switch(g, _rStripSwitch, false, true);

            // 快捷配色
            y = _rOff.Y - 14;
            using (var p = new Pen(Divider)) g.DrawLine(p, 0, y, W, y);
            using (var f = new Font("Microsoft YaHei UI", 10f, FontStyle.Bold))
                DrawText(g, "快捷配色", Text, f, Pad, _rOff.Y + 2);
            Pill(g, _rOff, "全部熄灯", false, 8f);
            for (int i = 0; i < Quick.Length; i++)
            {
                var c = ColorTranslator.FromHtml(Quick[i][0]);
                var r = _rQuick[i];
                using (var b = new SolidBrush(Color.FromArgb(0x2E, 0x2F, 0x30))) FillRound(g, b, r, 6);
                using (var p = new Pen(Border)) DrawRound(g, p, r, 6);
                using (var b = new SolidBrush(c)) FillRound(g, b, new Rectangle(r.X + 8, r.Y + 7, 12, 12), 3);
                using (var f = new Font("Microsoft YaHei UI", 8.5f))
                    DrawText(g, Quick[i][1], Text, f, r.X + 26, r.Y + 5);
            }

            // footer
            using (var p = new Pen(Divider)) g.DrawLine(p, 0, ClientSize.Height - 66, W, ClientSize.Height - 66);
            using (var f = new Font("Microsoft YaHei UI", 8.5f))
                DrawText(g, "↗ 打开完整网页控制台", Accent, f, _rOpen.X, _rOpen.Y + 7);
            Pill(g, _rApply, "应用", true, 9f);

            // 反馈行
            if (_feedback != "" && (DateTime.UtcNow - _feedbackAt).TotalSeconds < 6)
            {
                using (var f = new Font("Microsoft YaHei UI", 8f))
                {
                    var sz = g.MeasureString(_feedback, f);
                    using (var b = new SolidBrush(Color.FromArgb(0x2E, 0x2F, 0x30)))
                        FillRound(g, b, new Rectangle(Pad, ClientSize.Height - 26, W - Pad * 2, 20), 4);
                    DrawText(g, _feedback, Muted, f, Pad + 8, ClientSize.Height - 25);
                }
            }

            using (var p = new Pen(Border)) DrawRound(g, p, new Rectangle(0, 0, W - 1, Height - 1), 10);
        }

        int Section(Graphics g, int y, string title, Rectangle sw, bool on)
        {
            using (var f = new Font("Microsoft YaHei UI", 10f, FontStyle.Bold))
                DrawText(g, title, Text, f, Pad, y + 12);
            Switch(g, sw, on, false);
            _sectionBottom = y + 40;
            return y + 44;
        }
        int _sectionBottom;

        void Slider(Graphics g, string label, int value, int max, Rectangle r, bool isBright)
        {
            using (var f = new Font("Microsoft YaHei UI", 8.5f))
                DrawText(g, label, Muted, f, Pad, r.Y + 1);
            int ty = r.Y + 9;
            using (var b = new SolidBrush(Track)) FillRound(g, b, new Rectangle(r.X, ty - 2, r.Width, 4), 2);
            double t = max == 0 ? 0 : Math.Max(0, Math.Min(1, value / (double)max));
            using (var b = new SolidBrush(_power ? Dot : Track))
                FillRound(g, b, new Rectangle(r.X, ty - 2, Math.Max(3, (int)(r.Width * t)), 4), 2);
            int hx = r.X + (int)(r.Width * t);
            using (var b = new SolidBrush(Accent)) g.FillEllipse(b, hx - 7, ty - 7, 14, 14);
            using (var f = new Font("Microsoft YaHei UI", 8.5f))
            {
                string val = isBright ? (int)Math.Round(value / (double)max * 100) + "%" : value + "/" + max;
                var sz = g.MeasureString(val, f);
                DrawText(g, val, Muted, f, W - Pad - sz.Width, r.Y + 1);
            }
        }

        void Switch(Graphics g, Rectangle r, bool on, bool disabled)
        {
            using (var b = new SolidBrush(disabled ? Color.FromArgb(0x3A, 0x3B, 0x3C) : (on ? Dot : Track)))
                FillRound(g, b, r, r.Height / 2);
            int kx = on ? r.Right - r.Height + 2 : r.X + 2;
            using (var b = new SolidBrush(disabled ? Color.FromArgb(0x6A, 0x6B, 0x6C) : Color.FromArgb(0xF2, 0xF4, 0xF4)))
                g.FillEllipse(b, kx, r.Y + 2, r.Height - 4, r.Height - 4);
        }

        void Pill(Graphics g, Rectangle r, string text, bool primary, float fs)
        {
            using (var b = new SolidBrush(primary ? Dot : Color.FromArgb(0x2E, 0x2F, 0x30)))
                FillRound(g, b, r, 6);
            if (!primary)
                using (var p = new Pen(Border)) DrawRound(g, p, r, 6);
            using (var f = new Font("Microsoft YaHei UI", fs, primary ? FontStyle.Bold : FontStyle.Regular))
            {
                var sz = g.MeasureString(text, f);
                DrawText(g, text, primary ? Color.FromArgb(0x1B, 0x24, 0x25) : Text, f,
                    r.X + (r.Width - sz.Width) / 2, r.Y + (r.Height - sz.Height) / 2 + 1);
            }
        }

        static void DrawText(Graphics g, string s, Color c, Font f, float x, float y)
        {
            using (var b = new SolidBrush(c)) g.DrawString(s, f, b, x, y);
        }

        static void FillRound(Graphics g, Brush b, Rectangle r, int rad)
        {
            using (var p = Round(r, rad)) g.FillPath(b, p);
        }
        static void DrawRound(Graphics g, Pen pen, Rectangle r, int rad)
        {
            using (var p = Round(r, rad)) g.DrawPath(pen, p);
        }
        static GraphicsPath Round(Rectangle r, int rad)
        {
            var p = new GraphicsPath();
            int d = Math.Max(1, rad * 2);
            if (d > r.Height) d = r.Height;
            p.AddArc(r.X, r.Y, d, d, 180, 90);
            p.AddArc(r.Right - d, r.Y, d, d, 270, 90);
            p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
            p.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
            p.CloseFigure();
            return p;
        }

        static Color HsvColor(double h)
        {
            int i = (int)(h * 6);
            double f = h * 6 - i;
            double q = 1 - f;
            switch (i % 6)
            {
                case 0: return Color.FromArgb(255, (int)(255 * f), 0);
                case 1: return Color.FromArgb((int)(255 * q), 255, 0);
                case 2: return Color.FromArgb(0, 255, (int)(255 * f));
                case 3: return Color.FromArgb(0, (int)(255 * q), 255);
                case 4: return Color.FromArgb((int)(255 * f), 0, 255);
                default: return Color.FromArgb(255, 0, (int)(255 * q));
            }
        }

        // ---------------------------------------------------------------- 交互
        void OnDown(object sender, MouseEventArgs e)
        {
            var p = e.Location;
            if (_rClose.Contains(p)) { Hide(); return; }
            if (_rSwitch.Contains(p)) { _power = !_power; _feedback = _power ? "灯光已开启" : "灯光已关闭"; _feedbackAt = DateTime.UtcNow; if (PowerToggled != null) PowerToggled(_power); Invalidate(); return; }
            if (HitSlider(_rBright, p)) { _dragSlider = 1; SetSlider(1, p.X); return; }
            if (HitSlider(_rSpeed, p)) { _dragSlider = 2; SetSlider(2, p.X); return; }
            for (int i = 0; i < _rModes.Count; i++)
                if (_rModes[i].Contains(p)) { ApplyMode(i); return; }
            for (int i = 0; i < _rDots.Count; i++)
                if (_rDots[i].Contains(p)) { Pick(_rDots[i].Contains(p) ? Palette[i] : _color); return; }
            var customR = new Rectangle(_rDots[_rDots.Count - 1].Right + 8, _rDots[0].Y, 80, 22);
            if (customR.Contains(p)) { Custom(); return; }
            for (int i = 0; i < _rQuick.Count; i++)
                if (_rQuick[i].Contains(p)) { Pick(Quick[i][0]); return; }
            if (_rOff.Contains(p)) { _power = false; _feedback = "已全部熄灯"; _feedbackAt = DateTime.UtcNow; if (PowerToggled != null) PowerToggled(false); Invalidate(); return; }
            if (_rApply.Contains(p)) { _feedback = "已应用：" + _color + " · 亮度 " + (int)Math.Round(_brightness / 9.0 * 100) + "%"; _feedbackAt = DateTime.UtcNow; if (PresetApplied != null) PresetApplied(); Invalidate(); return; }
            if (_rOpen.Contains(p)) { if (OpenPanelRequested != null) OpenPanelRequested(); Hide(); return; }
            if (_rStripSwitch.Contains(p)) { _feedback = "竖条灯软件控制未通过验证，已禁用"; _feedbackAt = DateTime.UtcNow; Invalidate(); return; }
        }

        static bool HitSlider(Rectangle r, Point p)
        {
            return p.X >= r.X - 8 && p.X <= r.Right + 8 && p.Y >= r.Y - 8 && p.Y <= r.Bottom + 8;
        }

        void OnMove(object sender, MouseEventArgs e)
        {
            if (_dragSlider == 0) return;
            SetSlider(_dragSlider, e.X);
        }

        void OnUp(object sender, MouseEventArgs e) { _dragSlider = 0; }

        void SetSlider(int which, int x)
        {
            if (which == 1)
            {
                double t = Math.Max(0, Math.Min(1, (x - _rBright.X) / (double)_rBright.Width));
                int v = (int)Math.Round(t * 9);
                if (v != _brightness)
                {
                    _brightness = v;
                    if (BrightnessChanged != null) BrightnessChanged(v);
                }
            }
            else
            {
                double t = Math.Max(0, Math.Min(1, (x - _rSpeed.X) / (double)_rSpeed.Width));
                int v = (int)Math.Round(t * 4);
                if (v != _speed)
                {
                    _speed = v;
                    if (SpeedChanged != null) SpeedChanged(v);
                }
            }
            Invalidate();
        }

        void ApplyMode(int i)
        {
            _mode = Modes[i][0];
            _power = true;
            _feedback = "灯效：" + Modes[i][1];
            _feedbackAt = DateTime.UtcNow;
            if (ModeChanged != null) ModeChanged(_mode);
            Invalidate();
        }

        void Pick(string hex)
        {
            _color = hex;
            _power = true;
            _feedback = "颜色：" + hex;
            _feedbackAt = DateTime.UtcNow;
            if (ColorPicked != null) ColorPicked(hex);
            Invalidate();
        }

        void Custom()
        {
            using (var dlg = new ColorDialog { FullOpen = true, AnyColor = true })
            {
                if (dlg.ShowDialog(this) == DialogResult.OK)
                    Pick("#" + dlg.Color.R.ToString("x2") + dlg.Color.G.ToString("x2") + dlg.Color.B.ToString("x2"));
            }
        }

        // ---------------------------------------------------------------- 对外
        public void ShowNearCursor()
        {
            var screen = Screen.FromPoint(Cursor.Position);
            var wa = screen.WorkingArea;
            int x = Cursor.Position.X - Width / 2;
            int y = Cursor.Position.Y - Height - 10;
            if (y < wa.Top) y = wa.Top + 8;
            if (x + Width > wa.Right) x = wa.Right - Width - 8;
            if (x < wa.Left) x = wa.Left + 8;
            Location = new Point(x, y);
            Show();
            Activate();
            Invalidate();
        }

        protected override void OnDeactivate(EventArgs e)
        {
            base.OnDeactivate(e);
            Hide();
        }

        protected override void OnShown(EventArgs e)
        {
            base.OnShown(e);
            using (var p = Round(new Rectangle(0, 0, Width, Height), 10))
                Region = new Region(p);
        }

        public void UpdateState(bool connected, string link, int brightness, int speed, bool power, string note)
        {
            _connected = connected;
            _status = connected ? (string.IsNullOrEmpty(link) ? "已连接" : link) : "未连接";
            _status = "● " + _status + (string.IsNullOrEmpty(note) ? "" : " · " + note);
            if (brightness >= 0) _brightness = Math.Max(0, Math.Min(9, brightness));
            if (speed >= 0) _speed = Math.Max(0, Math.Min(4, speed));
            _power = power;
            Invalidate();
        }

        public void SetMode(string mode) { _mode = mode; Invalidate(); }
        public void SetColor(string hex) { _color = hex; Invalidate(); }
    }
}