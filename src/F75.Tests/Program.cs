// F75.Tests — 协议单元测试（不依赖硬件，可在无键盘时运行）
using System;
using F75.Core;
using F75.Core.Protocol;

static class Program
{
    static int _pass, _fail;

    static int DongleTransportProbe()
    {
        foreach (var d in HidEnumerator.List())
        {
            if (d.VendorId == F75Proto.DongleVid && d.ProductId == F75Proto.DonglePid && d.UsagePage == 0xFF02)
            {
                var hid = new HidDevice(d.Path);
                var tr = new F75.Core.DongleTransport(hid);
                Console.WriteLine("transport created");
                try { Console.WriteLine("online = " + tr.Online()); }
                catch (Exception ex) { Console.WriteLine("online throw " + ex.GetType().Name + ": " + ex.Message); }
                try
                {
                    var sw = System.Diagnostics.Stopwatch.StartNew();
                    var led = tr.ReadLed();
                    Console.WriteLine("led len=" + led.Length + " ms=" + sw.ElapsedMilliseconds + " mode=" + led[10]);
                }
                catch (Exception ex) { Console.WriteLine("led throw " + ex.GetType().Name + ": " + ex.Message); }
                try { Console.WriteLine("battery = " + tr.Battery()); }
                catch (Exception ex) { Console.WriteLine("battery throw " + ex.Message); }
                return 0;
            }
        }
        Console.WriteLine("no dongle iface");
        return 1;
    }

    /// 2.4G 裸链路探测：直接写 0x07 / 0x44，逐帧打印读到什么，用于定位 C# 与 Python 差异
    static int DongleProbe()
    {
        HidDevice dev = null;
        foreach (var d in HidEnumerator.List())
        {
            if (d.VendorId == F75Proto.DongleVid && d.ProductId == F75Proto.DonglePid && d.UsagePage == 0xFF02)
            {
                Console.WriteLine("path=" + d.Path + " in=" + d.InLength + " out=" + d.OutLength);
                dev = new HidDevice(d.Path);
                break;
            }
        }
        if (dev == null) { Console.WriteLine("没有接收器命令接口"); return 1; }
        try
        {
            foreach (var cmd in new byte[] { 0x07, 0x44 })
            {
                var pkt = Packet.Build(cmd, 1, 0, 0, null);
                Console.WriteLine("-> send " + BitConverter.ToString(pkt));
                try { dev.Write(pkt, 800); Console.WriteLine("   write ok"); }
                catch (Exception ex) { Console.WriteLine("   write fail " + ex.Message); continue; }
                var sw = System.Diagnostics.Stopwatch.StartNew();
                int got = 0;
                while (sw.ElapsedMilliseconds < 2500 && got < 8)
                {
                    try
                    {
                        var r = dev.Read(20, 400);
                        Console.WriteLine("   <- " + (r == null ? "null" : BitConverter.ToString(r)));
                        got++;
                    }
                    catch (TimeoutException) { }
                    catch (Exception ex) { Console.WriteLine("   read fail " + ex.GetType().Name + ": " + ex.Message); break; }
                }
                Console.WriteLine("   cmd 0x" + cmd.ToString("x2") + " got " + got + " reads");
                System.Threading.Thread.Sleep(150);
            }
        }
        finally { dev.Dispose(); }
        return 0;
    }

    static void Check(string name, bool ok, string detail = "")
    {
        if (ok) { _pass++; Console.WriteLine("  PASS  " + name); }
        else { _fail++; Console.WriteLine("  FAIL  " + name + (detail == "" ? "" : "  -> " + detail)); }
    }

    static void Eq<T>(string name, T actual, T expected)
    {
        bool ok = Equals(actual, expected);
        Check(name, ok, "实际 " + actual + " / 期望 " + expected);
    }

    static int Main(string[] args)
    {
        if (args.Length > 0 && args[0] == "dongle-raw") return DongleProbe();
        if (args.Length > 0 && args[0] == "dongle-transport") return DongleTransportProbe();
        Console.WriteLine("== 1. 块选择器 ==");
        Eq("0x84 灯光块 -> 0x01", BlockSelector.ForCommand(0x84), (byte)0x01);
        Eq("0x86 单键配色 -> 0x01", BlockSelector.ForCommand(0x86), (byte)0x01);
        Eq("0x8A 调色板 -> 0x00", BlockSelector.ForCommand(0x8A), (byte)0x00);
        Eq("0x83 矩阵 -> 0x01", BlockSelector.ForCommand(0x83), (byte)0x01);

        Console.WriteLine("== 1b. 灯区地址不重叠 ==");
        var overlap = LedLayout.Overlap();
        Check("KeyIds 与 StripIds 交集必须为空", overlap.Length == 0,
              overlap.Length == 0 ? "" : "重叠地址: " + string.Join(",", overlap));
        Check("灯位布局整体有效", LedLayout.IsValid());
        Check("80 键地址互不重复", new System.Collections.Generic.HashSet<int>(LedLayout.KeyIds).Count == 80);
        var nonKey = LedLayout.CandidateNonKeySlots;
        bool noneIsKey = System.Array.TrueForAll(nonKey, x => System.Array.IndexOf(LedLayout.KeyIds, x) < 0);
        Check("候选非按键地址不与 80 键重叠", noneIsKey, "候选数 " + nonKey.Length);

        Console.WriteLine("== 2. 请求帧布局 ==");
        var req = WireFormat.BuildRequest(0x84, 128, null, BlockSelector.ForCommand(0x84));
        Eq("报表ID=6", req[0], (byte)0x06);
        Eq("命令字节", req[1], (byte)0x84);
        Eq("块选择器在 [4]", req[4], (byte)0x01);
        Eq("长度低字节 128", req[6], (byte)0x80);
        Eq("长度高字节 0", req[7], (byte)0x00);
        Eq("总长 520", req.Length, 520);

        var preq = WireFormat.BuildRequest(0x8A, 512, null, BlockSelector.ForCommand(0x8A));
        Eq("调色板请求选择器=0", preq[4], (byte)0x00);
        Eq("调色板长度 512 低字节", preq[6], (byte)0x00);
        Eq("调色板长度 512 高字节", preq[7], (byte)0x02);

        var withData = WireFormat.BuildRequest(0x04, 3, new byte[] { 1, 2, 3 }, 0x01);
        Eq("数据从 [8] 开始", withData[8], (byte)1);
        Eq("数据第三字节", withData[10], (byte)3);

        Console.WriteLine("== 3. 应答解析 ==");
        var good = new byte[520];
        good[0] = 0x06; good[1] = 0x84; good[6] = 128;
        good[8] = 0xAA;
        var r1 = WireFormat.Parse(good, 0x84);
        Check("正常应答解析成功", r1.Ok, r1.Reason);
        Eq("声明长度", r1.DeclaredLength, 128);
        Eq("数据长度", r1.Data.Length, 128);
        Eq("数据首字节", r1.Data[0], (byte)0xAA);

        var mismatch = new byte[520];
        mismatch[0] = 0x06; mismatch[1] = 0x8A; mismatch[6] = 128;
        var r2 = WireFormat.Parse(mismatch, 0x84);
        Check("命令回显不符必须拒绝", !r2.Ok && r2.Reason.Contains("回显"), r2.Reason);

        var badId = new byte[520];
        badId[0] = 0x07; badId[1] = 0x84; badId[6] = 128;
        Check("报表 ID 不符必须拒绝", !WireFormat.Parse(badId, 0x84).Ok);

        var overflow = new byte[520];
        overflow[0] = 0x06; overflow[1] = 0x84; overflow[6] = 0xFF; overflow[7] = 0x02;
        Check("长度越界必须拒绝", !WireFormat.Parse(overflow, 0x84).Ok);

        Console.WriteLine("== 4. 灯光块 ==");
        var raw = new byte[128];
        raw[126] = 0x5A; raw[127] = 0xA5;
        raw[0x0A] = 8;       // 模式
        raw[0x0B] = 1;       // 旋钮=音量
        raw[0x3A + 7 * 2] = 5;          // 模式8 槽位7 亮度
        raw[0x3A + 7 * 2 + 1] = 0x33;   // 高4位=速度3，低4位=色号3
        var led = new LedBlock(raw);
        Check("魔数校验", led.MagicOk);
        Eq("模式", led.Mode, 8);
        Eq("槽位亮度", led.Brightness(8), 5);
        Eq("槽位速度", led.SpeedValue(8), 3);
        Eq("槽位色号", led.ColorIndex(8), 3);
        Eq("旋钮值保留", led.Knob, 1);
        led.SetSlot(8, 9, 4, 7);
        Eq("改槽位后亮度", led.Brightness(8), 9);
        Eq("改槽位后速度", led.SpeedValue(8), 4);
        Eq("改槽位后色号", led.ColorIndex(8), 7);
        Eq("改槽位不影响旋钮", led.Knob, 1);

        var badMagic = new byte[128];
        Check("魔数错误应识别", !new LedBlock(badMagic).MagicOk);

        Console.WriteLine("== 5. 单键配色平面布局 ==");
        var list = new System.Collections.Generic.List<byte[]>();
        for (int i = 0; i < 126; i++) list.Add(new byte[] { 0, 0, 0 });
        list[3] = new byte[] { 0x11, 0x22, 0x33 };
        var colors = Colors.FromRgbPerLed(list);
        Eq("块长度 378", colors.Length, 378);
        Eq("R 平面在 [3]", colors[3], (byte)0x11);
        Eq("G 平面在 126+3", colors[126 + 3], (byte)0x22);
        Eq("B 平面在 252+3", colors[252 + 3], (byte)0x33);
        Eq("灯位数识别", Colors.Count(colors), 126);

        Console.WriteLine("== 6. 2.4G 分帧与校验和 ==");
        // 真机应答帧：13 07 01 00 01 00 ... 1C（长度字段=1，数据 0x00）
        var online = Packet.Build(0x07, 1, 0, 0, new byte[] { 0x00 });
        Eq("报表 ID 0x13", online[0], (byte)0x13);
        Eq("命令 0x07", online[1], (byte)0x07);
        Eq("长度字段 1", online[4], (byte)0x01);
        Eq("在线查询校验和 0x1C（与真机应答帧一致）", online[19], (byte)0x1C);
        Check("整帧字节与真机一致（前 5 字节）",
              online[0] == 0x13 && online[1] == 0x07 && online[2] == 0x01 && online[3] == 0x00 && online[4] == 0x01);
        var frame = Packet.Build(0x88, 1, 0, 2, new byte[] { 0xFF, 0x00, 0x00 });
        Eq("sub<<4|len", frame[4], (byte)((2 << 4) | 3));
        Eq("数据落在 [5]", frame[5], (byte)0xFF);
        int sum = 0;
        for (int i = 0; i < 19; i++) sum += frame[i];
        Eq("校验和等于前19字节之和", frame[19], (byte)(sum & 0xFF));
        var chunked = Packet.Build(0x04, 2, 1, 0, new byte[14]);
        Eq("分片总数", chunked[2], (byte)2);
        Eq("分片号", chunked[3], (byte)1);
        Eq("满片长度 14", chunked[4] & 0x0F, 14);

        Console.WriteLine("== 7. 写入门禁 ==");
        Check("默认拒绝持久写入", !WriteGuard.IsAuthorized);
        bool threw = false;
        try { WriteGuard.Require("测试"); } catch (PersistentWriteBlockedException) { threw = true; }
        Check("未授权时抛异常", threw);
        WriteGuard.Authorize("单元测试", 5);
        Check("授权后放行", WriteGuard.IsAuthorized);
        Eq("授权原因可追溯", WriteGuard.Reason, "单元测试");
        WriteGuard.Revoke();
        Check("撤销后重新拒绝", !WriteGuard.IsAuthorized);
        bool threwEmpty = false;
        try { WriteGuard.Authorize("  "); } catch (ArgumentException) { threwEmpty = true; }
        Check("空原因不允许授权", threwEmpty);

        Console.WriteLine();
        Console.WriteLine("总计: " + _pass + " 通过 / " + _fail + " 失败");
        return _fail == 0 ? 0 : 1;
    }
}