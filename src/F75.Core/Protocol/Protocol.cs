// F75.Core — 协议常量与数据块编解码
using System;
using System.Collections.Generic;
using System.Text;

namespace F75.Core.Protocol
{
    public static class F75Proto
    {
        public const ushort WiredVid = 0x258A, WiredPid = 0x010C;
        public const ushort DongleVid = 0x3554, DonglePid = 0xFA09;
        public const byte ModelCode = 0xCD;          // AULA F75
        public const int LedSize = 128;
        public const int ColorLights = 126;          // 单键配色灯位数（平面布局）
        public const int PaletteSize = 512;
        public const int MatrixSize = 512;
        public const byte ReportId = 0x06;           // 有线 feature 报表 ID
        public const byte DongleReportId = 0x13;     // 2.4G vendor 报表 ID
        public const int DonglePacket = 20;
        public const int DongleChunk = 14;

        public const int OffApply = 0x09, OffMode = 0x0A, OffKnob = 0x0B, OffColorMode = 0x0C,
                         OffSleep = 0x18, OffSlots = 0x3A;
        public const int ModeCustom = 21, BrightCap = 9, SpeedMax = 4, Multicolor = 7;

        public static readonly ushort[] LedMagic = { 0x5A, 0xA5 };

        // 有线命令（读 = 0x80|写）
        public const byte WReadLed = 0x84, WWriteLed = 0x04;
        public const byte WReadColors = 0x86, WWriteColors = 0x06;
        public const byte WReadPalette = 0x8A, WWritePalette = 0x0A;
        public const byte WReadMatrix = 0x83, WWriteMatrix = 0x03;
        public const byte WDirect = 0x08;

        // 2.4G 命令
        public const byte DOnline = 0x07, DReadLed = 0x44, DWriteLed = 0x04,
                         DReadColors = 0x42, DWriteColors = 0x02, DReadPalette = 0x49,
                         DReadMatrix = 0x41, DBattery = 0x4A, DSave = 0x0A, DRealtime = 0x88;

        public sealed class Effect
        {
            public int Mode; public string Name; public int Slot; public bool Speed, Color, Multi;
            public Effect(int m, string n, int s, bool sp, bool c, bool mu)
            { Mode = m; Name = n; Slot = s; Speed = sp; Color = c; Multi = mu; }
        }

        public static readonly Effect[] Effects =
        {
            new Effect(1, "常亮", 0, false, true, true),
            new Effect(2, "呼吸", 1, true, true, true),
            new Effect(3, "彩虹", 2, true, false, false),
            new Effect(4, "消散", 3, true, true, true),
            new Effect(5, "雨滴", 4, true, true, true),
            new Effect(6, "彩虹轮", 5, true, false, false),
            new Effect(7, "涟漪", 6, true, true, true),
            new Effect(8, "星光", 7, true, true, true),
            new Effect(10, "蛇形", 9, true, true, true),
            new Effect(11, "霓虹流", 10, true, true, true),
            new Effect(12, "按键响应", 11, true, true, true),
            new Effect(13, "波浪", 12, true, true, true),
            new Effect(15, "风车", 14, true, false, false),
            new Effect(16, "彩色瀑布", 15, true, false, false),
            new Effect(17, "绽放", 16, true, false, false),
            new Effect(21, "单键自定义", 18, false, false, false),
        };

        public static Effect EffectOf(int mode)
        {
            foreach (var e in Effects) if (e.Mode == mode) return e;
            return null;
        }

        public static readonly Dictionary<int, int> SleepTable = new Dictionary<int, int>
        {
            {2,60},{3,90},{4,120},{6,180},{8,240},{10,300},{20,600},{30,900},{40,1200}
        };
    }

    /// 128 字节灯光配置块。所有写入都必须基于"当前块 + 改目标字节"，禁止整块臆造。
    public sealed class LedBlock
    {
        public byte[] Raw { get; private set; }

        public LedBlock(byte[] raw)
        {
            if (raw == null || raw.Length < F75Proto.LedSize) throw new ArgumentException("灯光块长度不足");
            Raw = new byte[F75Proto.LedSize];
            Array.Copy(raw, Raw, F75Proto.LedSize);
        }

        public LedBlock Clone() { return new LedBlock(Raw); }

        public bool MagicOk { get { return Raw[126] == F75Proto.LedMagic[0] && Raw[127] == F75Proto.LedMagic[1]; } }
        public int Mode { get { return Raw[F75Proto.OffMode]; } set { Raw[F75Proto.OffMode] = (byte)value; } }
        public int Apply { get { return Raw[F75Proto.OffApply]; } set { Raw[F75Proto.OffApply] = (byte)value; } }
        public int Knob { get { return Raw[F75Proto.OffKnob]; } }
        public int ColorMode { get { return Raw[F75Proto.OffColorMode]; } set { Raw[F75Proto.OffColorMode] = (byte)value; } }
        public int SleepRaw { get { return Raw[F75Proto.OffSleep]; } set { Raw[F75Proto.OffSleep] = (byte)value; } }

        public string ModeName
        {
            get { var e = F75Proto.EffectOf(Mode); return e == null ? ("未知(" + Mode + ")") : e.Name; }
        }

        public string SleepText
        {
            get { int s; return F75Proto.SleepTable.TryGetValue(SleepRaw, out s) ? (s + " 秒") : ("原始值 " + SleepRaw); }
        }

        public int Brightness(int mode)
        {
            var e = F75Proto.EffectOf(mode);
            if (e == null || e.Slot < 0) return 0;
            return Raw[F75Proto.OffSlots + e.Slot * 2];
        }

        public int SpeedValue(int mode)
        {
            var e = F75Proto.EffectOf(mode);
            if (e == null || e.Slot < 0) return 0;
            return Raw[F75Proto.OffSlots + e.Slot * 2 + 1] >> 4;
        }

        public int ColorIndex(int mode)
        {
            var e = F75Proto.EffectOf(mode);
            if (e == null || e.Slot < 0) return 0;
            return Raw[F75Proto.OffSlots + e.Slot * 2 + 1] & 0x0F;
        }

        /// 只改亮度/速度/色号，其它字节保持（尤其 0x0B 旋钮）。
        public void SetSlot(int mode, int brightness, int speed, int colorIndex)
        {
            var e = F75Proto.EffectOf(mode);
            if (e == null || e.Slot < 0) return;
            int o = F75Proto.OffSlots + e.Slot * 2;
            Raw[o] = (byte)Math.Min(F75Proto.BrightCap, Math.Max(0, brightness));
            Raw[o + 1] = (byte)(((Math.Min(F75Proto.SpeedMax, Math.Max(0, speed)) & 0x0F) << 4) | (colorIndex & 0x0F));
        }

        public string Describe()
        {
            var sb = new StringBuilder();
            sb.AppendLine("模式: " + Mode + " " + ModeName + "  魔数: " + (MagicOk ? "正常" : "异常"));
            sb.AppendLine("自定义标志: " + Apply + "  旋钮功能: " + (Knob == 0 ? "灯光" : "音量") + "  颜色模式: " + ColorMode);
            sb.AppendLine("休眠: " + SleepText);
            foreach (var e in F75Proto.Effects)
            {
                if (e.Slot < 0) continue;
                sb.AppendLine(string.Format("  {0,2} {1,-8} 亮度 {2} 速度 {3} 色号 {4}",
                    e.Mode, e.Name, Brightness(e.Mode), SpeedValue(e.Mode), ColorIndex(e.Mode)));
            }
            return sb.ToString();
        }
    }

    public static class Colors
    {
        public static int Count(byte[] block)
        {
            if (block.Length >= 126 * 3 && block.Length <= 128 * 3) return 126;
            return block.Length / 3;
        }

        public static byte[] FromRgbPerLed(IList<byte[]> rgb)
        {
            int n = F75Proto.ColorLights;
            var block = new byte[n * 3];
            for (int i = 0; i < n && i < rgb.Count; i++)
            {
                block[i] = rgb[i][0];
                block[n + i] = rgb[i][1];
                block[2 * n + i] = rgb[i][2];
            }
            return block;
        }
    }

    public static class Packet
    {
        public static byte Checksum(byte[] p)
        {
            int s = 0;
            for (int i = 0; i < 19 && i < p.Length; i++) s += p[i];
            return (byte)(s & 0xFF);
        }

        public static byte[] Build(byte cmd, byte total, byte index, int sub, byte[] chunk)
        {
            var p = new byte[F75Proto.DonglePacket];
            p[0] = F75Proto.DongleReportId;
            p[1] = cmd;
            p[2] = total;
            p[3] = index;
            int len = chunk == null ? 0 : Math.Min(chunk.Length, F75Proto.DongleChunk);
            p[4] = (byte)((sub << 4) | len);
            for (int i = 0; i < len; i++) p[5 + i] = chunk[i];
            p[19] = Checksum(p);
            return p;
        }
    }
}