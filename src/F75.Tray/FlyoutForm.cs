// F75.Tray — R4 原生托盘浮窗（左键弹出，点外部收起）
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace F75.Tray
{
    public sealed class FlyoutForm : Form
    {
        public event Action<bool> MasterToggled;
        public event Action<string> ColorPicked;
        public event Action<int> BrightnessChanged;
        public event Action<int> SpeedChanged;
        public event Action<string> PresetChosen;
        public event Action OpenPanelRequested;
        public event Action SettingsRequested;
        public event Action QuitRequested;

        readonly Panel _head;
        readonly Label _status, _device, _battery, _stripNote;
        readonly CheckBox _master;
        readonly TableLayoutPanel _swatches;
        readonly TrackBar _bright, _speed;
        readonly Label _brightVal, _speedVal;
        readonly FlowLayoutPanel _presets;
        readonly Panel _strip;
        bool _suppress;

        static readonly string[] Colors =
        {
            "#ff5a5a", "#ff9f43", "#ffd166", "#8fe388", "#62d3d9", "#5b8def", "#b28dff", "#ffffff"
        };

        public FlyoutForm()
        {
            FormBorderStyle = FormBorderStyle.None;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.Manual;
            AutoScaleMode = AutoScaleMode.Dpi;
            BackColor = Color.White;
            ClientSize = new Size(360, 452);
            DoubleBuffered = true;
            Padding = new Padding(1);

            _head = new Panel { Dock = DockStyle.Top, Height = 44, BackColor = Color.FromArgb(37, 52, 58) };
            var title = new Label
            {
                Text = "F75 Atelier",
                ForeColor = Color.FromArgb(192, 239, 235),
                Font = new Font("Microsoft YaHei UI", 11F, FontStyle.Bold),
                AutoSize = true,
                Location = new Point(14, 12)
            };
            _master = new CheckBox
            {
                Text = "灯光",
                ForeColor = Color.White,
                AutoSize = true,
                Location = new Point(250, 13),
                Checked = true
            };
            _master.CheckedChanged += (s, e) =>
            {
                if (_suppress) return;
                if (MasterToggled != null) MasterToggled(_master.Checked);
            };
            _head.Controls.Add(title);
            _head.Controls.Add(_master);
            Controls.Add(_head);

            _status = MakeLabel("● 正在连接…", 12, 54, 330, Color.FromArgb(90, 106, 96));
            _device = MakeLabel("设备：—", 12, 74, 170, Color.FromArgb(120, 132, 126));
            _battery = MakeLabel("电量：未验证", 186, 74, 160, Color.FromArgb(120, 132, 126));

            var colorTitle = MakeLabel("颜色", 12, 100, 60, Color.FromArgb(58, 74, 64), true);
            _swatches = new TableLayoutPanel
            {
                Location = new Point(12, 122),
                Size = new Size(332, 34),
                ColumnCount = 8,
                RowCount = 1
            };
            for (int i = 0; i < Colors.Length; i++)
            {
                var c = Colors[i];
                var b = new Button
                {
                    BackColor = ColorTranslator.FromHtml(c),
                    Size = new Size(36, 32),
                    Margin = new Padding(2),
                    FlatStyle = FlatStyle.Flat,
                    TabStop = false
                };
                b.FlatAppearance.BorderColor = Color.FromArgb(210, 220, 214);
                b.Click += (s, e) => { if (ColorPicked != null) ColorPicked(c); };
                _swatches.Controls.Add(b, i, 0);
            }

            var custom = new Button
            {
                Text = "自定义颜色…",
                Location = new Point(12, 162),
                Size = new Size(110, 28),
                FlatStyle = FlatStyle.Flat,
                Font = new Font("Microsoft YaHei UI", 9F)
            };
            custom.FlatAppearance.BorderColor = Color.FromArgb(210, 220, 214);
            custom.Click += (s, e) => PickCustom();

            _brightVal = MakeLabel("亮度 6", 132, 160, 90, Color.FromArgb(58, 74, 64));
            _bright = new TrackBar
            {
                Minimum = 0, Maximum = 9, Value = 6, TickStyle = TickStyle.None,
                Location = new Point(196, 158), Width = 148, Height = 28
            };
            _bright.ValueChanged += (s, e) =>
            {
                _brightVal.Text = "亮度 " + _bright.Value;
                if (!_suppress && BrightnessChanged != null) BrightnessChanged(_bright.Value);
            };

            _speedVal = MakeLabel("速度 2", 132, 190, 90, Color.FromArgb(58, 74, 64));
            _speed = new TrackBar
            {
                Minimum = 0, Maximum = 4, Value = 2, TickStyle = TickStyle.None,
                Location = new Point(196, 188), Width = 148, Height = 28
            };
            _speed.ValueChanged += (s, e) =>
            {
                _speedVal.Text = "速度 " + _speed.Value;
                if (!_suppress && SpeedChanged != null) SpeedChanged(_speed.Value);
            };

            var presetTitle = MakeLabel("灯效 / 预设", 12, 226, 200, Color.FromArgb(58, 74, 64), true);
            _presets = new FlowLayoutPanel
            {
                Location = new Point(10, 248),
                Size = new Size(338, 76),
                AutoScroll = true,
                WrapContents = true
            };
            foreach (var name in new[] { "常亮", "呼吸", "彩虹", "星光", "波浪", "关闭" })
            {
                var n = name;
                var b = new Button
                {
                    Text = n,
                    Size = new Size(76, 30),
                    Margin = new Padding(3),
                    FlatStyle = FlatStyle.Flat,
                    Font = new Font("Microsoft YaHei UI", 9F)
                };
                b.FlatAppearance.BorderColor = Color.FromArgb(214, 222, 216);
                b.Click += (s, e) => { if (PresetChosen != null) PresetChosen(n); };
                _presets.Controls.Add(b);
            }

            _strip = new Panel
            {
                Location = new Point(12, 330),
                Size = new Size(336, 54),
                BackColor = Color.FromArgb(246, 248, 245)
            };
            var stripTitle = MakeLabel("竖条灯（Esc–F1）", 8, 6, 200, Color.FromArgb(58, 74, 64), true);
            _stripNote = MakeLabel("未验证 · 软件控制已禁用", 8, 26, 300, Color.FromArgb(150, 120, 60));
            _strip.Controls.Add(stripTitle);
            _strip.Controls.Add(_stripNote);

            var open = new Button
            {
                Text = "完整面板",
                Location = new Point(12, 396),
                Size = new Size(150, 34),
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(66, 107, 87),
                ForeColor = Color.White
            };
            open.FlatAppearance.BorderColor = Color.FromArgb(66, 107, 87);
            open.Click += (s, e) => { if (OpenPanelRequested != null) OpenPanelRequested(); };

            var settings = new Button
            {
                Text = "设置",
                Location = new Point(170, 396),
                Size = new Size(80, 34),
                FlatStyle = FlatStyle.Flat
            };
            settings.FlatAppearance.BorderColor = Color.FromArgb(210, 220, 214);
            settings.Click += (s, e) => { if (SettingsRequested != null) SettingsRequested(); };

            var quit = new Button
            {
                Text = "退出",
                Location = new Point(258, 396),
                Size = new Size(90, 34),
                FlatStyle = FlatStyle.Flat
            };
            quit.FlatAppearance.BorderColor = Color.FromArgb(226, 211, 180);
            quit.Click += (s, e) => { if (QuitRequested != null) QuitRequested(); };

            Controls.Add(_status);
            Controls.Add(_device);
            Controls.Add(_battery);
            Controls.Add(colorTitle);
            Controls.Add(_swatches);
            Controls.Add(custom);
            Controls.Add(_brightVal);
            Controls.Add(_bright);
            Controls.Add(_speedVal);
            Controls.Add(_speed);
            Controls.Add(presetTitle);
            Controls.Add(_presets);
            Controls.Add(_strip);
            Controls.Add(open);
            Controls.Add(settings);
            Controls.Add(quit);
        }

        static Label MakeLabel(string text, int x, int y, int w, Color color, bool bold = false)
        {
            return new Label
            {
                Text = text,
                Location = new Point(x, y),
                Size = new Size(w, 20),
                ForeColor = color,
                Font = new Font("Microsoft YaHei UI", 9F, bold ? FontStyle.Bold : FontStyle.Regular)
            };
        }

        void PickCustom()
        {
            using (var dlg = new ColorDialog { FullOpen = true, AnyColor = true })
            {
                if (dlg.ShowDialog(this) == DialogResult.OK && ColorPicked != null)
                {
                    ColorPicked(ColorTranslator.ToHtml(dlg.Color));
                }
            }
        }

        /// 在鼠标位置附近弹出，并保证落在当前显示器工作区内
        public void ShowNearCursor()
        {
            var screen = Screen.FromPoint(Cursor.Position);
            var wa = screen.WorkingArea;
            int x = Cursor.Position.X - Width / 2;
            int y = Cursor.Position.Y - Height - 12;
            if (y < wa.Top) y = wa.Top + 8;
            if (x + Width > wa.Right) x = wa.Right - Width - 8;
            if (x < wa.Left) x = wa.Left + 8;
            Location = new Point(x, y);
            Show();
            Activate();
        }

        protected override void OnDeactivate(EventArgs e)
        {
            base.OnDeactivate(e);
            Hide();
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            using (var pen = new Pen(Color.FromArgb(208, 218, 212)))
            {
                e.Graphics.DrawRectangle(pen, 0, 0, Width - 1, Height - 1);
            }
        }

        public void UpdateState(bool connected, string link, int brightness, int speed, bool masterOn, string note)
        {
            _suppress = true;
            try
            {
                _status.Text = connected ? "● 已连接 · " + link : "● 未连接";
                _status.ForeColor = connected ? Color.FromArgb(29, 107, 69) : Color.FromArgb(160, 120, 40);
                _device.Text = "设备：AULA F75" + (string.IsNullOrEmpty(note) ? "" : "（" + note + "）");
                _battery.Text = "电量：未验证";
                _battery.ForeColor = Color.FromArgb(150, 150, 150);
                if (brightness >= 0) { _bright.Value = Math.Min(9, brightness); _brightVal.Text = "亮度 " + _bright.Value; }
                if (speed >= 0) { _speed.Value = Math.Min(4, speed); _speedVal.Text = "速度 " + _speed.Value; }
                _master.Checked = masterOn;
                _stripNote.Text = "未验证 · 软件控制已禁用";
            }
            finally { _suppress = false; }
        }

        public void SetPresets(IEnumerable<string> names)
        {
            _presets.Controls.Clear();
            foreach (var name in names)
            {
                var n = name;
                var b = new Button
                {
                    Text = n,
                    Size = new Size(76, 30),
                    Margin = new Padding(3),
                    FlatStyle = FlatStyle.Flat,
                    Font = new Font("Microsoft YaHei UI", 9F)
                };
                b.FlatAppearance.BorderColor = Color.FromArgb(214, 222, 216);
                b.Click += (s, e) => { if (PresetChosen != null) PresetChosen(n); };
                _presets.Controls.Add(b);
            }
        }
    }
}
