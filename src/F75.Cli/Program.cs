// F75.Cli — 命令行诊断工具
using System;
using System.Collections.Generic;
using System.Threading;
using F75.Core;
using F75.Core.Protocol;

class Program
{
    static int Main(string[] args)
    {
        try
        {
            string cmd = args.Length > 0 ? args[0] : "diag";
            switch (cmd)
            {
                case "list": return List();
                case "diag": return Diag();
                case "model": return Model();
                case "scan": return Scan(args);
                case "backup": return Backup();
                case "bench": return Bench(args);
                default:
                    Console.WriteLine("用法: F75.Cli [list|diag|model|scan <from> <to> <秒>|backup]");
                    return 1;
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine("错误: " + ex.Message);
            return 2;
        }
    }

    static int List()
    {
        foreach (var d in HidEnumerator.List())
        {
            if (d.VendorId == 0x258A || d.VendorId == 0x3554)
                Console.WriteLine(d.ToString());
        }
        return 0;
    }

    static int Model()
    {
        using (var dev = F75Device.Connect(LinkKind.Wired))
        {
            Console.WriteLine("连接: " + dev.Transport.Kind);
            Console.WriteLine("型号码: 0x" + (dev.ModelCode.HasValue ? dev.ModelCode.Value.ToString("x2") : "??"));
        }
        return 0;
    }

    static int Diag()
    {
        using (var dev = F75Device.Connect())
        {
            Console.WriteLine("连接方式: " + dev.Transport.Kind);
            if (dev.Kind == LinkKind.Wired)
                Console.WriteLine("型号码: 0x" + (dev.ModelCode.HasValue ? dev.ModelCode.Value.ToString("x2") : "??") + "（AULA F75 = 0xCD）");
            else
                Console.WriteLine("在线: " + dev.Online() + "  电量: " + (dev.Battery.HasValue ? dev.Battery.Value + "%" : "未知"));

            if (dev.Kind == LinkKind.Dongle && dev.Online() == false)
            {
                Console.WriteLine("键盘不在线（休眠或未切到 2.4G）。请按一下键盘任意键后重试；本次不读取、不写入。");
                return 0;
            }
            var led = dev.ReadLed();
            Console.WriteLine("灯光块: " + led.Raw.Length + " 字节, 魔数 " + (led.MagicOk ? "正常" : "异常"));
            Console.Write(led.Describe());
            try
            {
                var colors = dev.ReadColors();
                Console.WriteLine("单键配色: " + colors.Length + " 字节, 非零 " + CountNonZero(colors));
            }
            catch (Exception ex) { Console.WriteLine("单键配色读取失败: " + ex.Message); }
            try
            {
                var pal = dev.ReadPalette();
                Console.WriteLine("调色板: " + pal.Length + " 字节, 前 7 色 " + PaletteHead(pal));
            }
            catch (Exception ex) { Console.WriteLine("调色板不可用: " + ex.Message); }
        }
        return 0;
    }

    static int Scan(string[] args)
    {
        int from = args.Length > 1 ? int.Parse(args[1]) : 0;
        int to = args.Length > 2 ? int.Parse(args[2]) : 89;
        double dwell = args.Length > 3 ? double.Parse(args[3]) : 1.2;
        if (to > 125) to = 125;
        using (var dev = F75Device.Connect(LinkKind.Wired))
        {
            var engine = dev.NewDirect();
            engine.Start();
            try
            {
                for (int led = from; led <= to; led++)
                {
                    engine.SetOnly(led, 255, 255, 255);
                    Console.WriteLine("LED " + led);
                    Thread.Sleep((int)(dwell * 1000));
                }
                engine.SetOnly(-1, 0, 0, 0);
                Thread.Sleep(400);
            }
            finally { engine.Stop(); }
        }
        return 0;
    }

    static int Bench(string[] args)
    {
        int target = args.Length > 1 ? int.Parse(args[1]) : 30;
        int seconds = args.Length > 2 ? int.Parse(args[2]) : 10;
        using (var dev = F75Device.Connect(LinkKind.Wired))
        {
            var engine = dev.NewDirect();
            engine.Start();
            var sw = System.Diagnostics.Stopwatch.StartNew();
            int last = 0;
            while (sw.Elapsed.TotalSeconds < seconds)
            {
                engine.SetOnly(0, 255, 255, 255);
                last = engine.FramesSent;
                System.Threading.Thread.Sleep(Math.Max(1, 1000 / target));
            }
            int frames = engine.FramesSent;
            engine.SetOnly(-1, 0, 0, 0);
            System.Threading.Thread.Sleep(200);
            engine.Stop();
            double actual = frames / sw.Elapsed.TotalSeconds;
            Console.WriteLine("目标 " + target + " FPS，实测 " + actual.ToString("0.0") + " FPS（" + frames + " 帧 / " + sw.Elapsed.TotalSeconds.ToString("0.0") + " 秒）");
            return 0;
        }
    }

    static int Backup()
    {
        using (var dev = F75Device.Connect())
        {
            var led = dev.ReadLed();
            string dir = System.IO.Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "backup");
            System.IO.Directory.CreateDirectory(dir);
            string file = System.IO.Path.Combine(dir, "F75-backup-" + DateTime.Now.ToString("yyyyMMdd-HHmmss") + ".json");
            var sb = new System.Text.StringBuilder();
            sb.Append("{");
            sb.Append("\"time\":\"" + DateTime.Now.ToString("s") + "\",");
            sb.Append("\"link\":\"" + dev.Transport.Kind + "\",");
            sb.Append("\"led\":\"" + BitConverter.ToString(led.Raw).Replace("-", "").ToLowerInvariant() + "\",");
            try { sb.Append("\"colors\":\"" + BitConverter.ToString(dev.ReadColors()).Replace("-", "").ToLowerInvariant() + "\","); } catch (Exception) { }
            sb.Append("\"palette\":\"\"}");
            System.IO.File.WriteAllText(file, sb.ToString());
            Console.WriteLine("已备份到 " + file);
        }
        return 0;
    }

    static int CountNonZero(byte[] b)
    {
        int n = 0; foreach (var x in b) if (x != 0) n++; return n;
    }

    static string PaletteHead(byte[] b)
    {
        var parts = new List<string>();
        for (int i = 0; i + 2 < Math.Min(21, b.Length); i += 3)
            parts.Add("#" + b[i].ToString("x2") + b[i + 1].ToString("x2") + b[i + 2].ToString("x2"));
        return string.Join(" ", parts);
    }
}