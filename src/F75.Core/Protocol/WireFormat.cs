// F75.Core — 有线帧格式（纯函数，可单测）
using System;

namespace F75.Core.Protocol
{
    /// 每个命令对应的“块选择器”（请求帧 payload[3]，即缓冲区第 4 字节）。
    /// 这是实测结论：取错时设备不报错，只会安静返回另一块内容或全零。
    public static class BlockSelector
    {
        public const byte Default = 0x01;

        public static byte ForCommand(byte cmd)
        {
            switch (cmd)
            {
                case 0x84: return 0x01;   // 灯光配置块
                case 0x86: return 0x01;   // 单键配色块
                case 0x8A: return 0x00;   // 调色板
                case 0x83: return 0x01;   // 键位矩阵
                case 0x82: return 0x00;   // 型号码查询
                default: return Default;
            }
        }
    }

    public sealed class WireReply
    {
        public bool Ok;
        public byte Echo;
        public int DeclaredLength;
        public byte[] Data;
        public string Reason;
    }

    public static class WireFormat
    {
        public const int BufferLength = 520;
        public const int HeaderBytes = 8;

        /// 构造 520 字节 feature 请求。[0]=报表ID 6，[1]=命令，[2]=层号，[4]=块选择器，[6..7]=长度，[8..]=数据。
        public static byte[] BuildRequest(byte cmd, int size, byte[] data = null, byte address = 0, byte sub = 0)
        {
            var req = new byte[BufferLength];
            req[0] = F75Proto.ReportId;
            req[1] = cmd;
            req[2] = sub;
            req[3] = 0x00;
            req[4] = address;
            req[5] = 0x00;
            req[6] = (byte)(size & 0xFF);
            req[7] = (byte)((size >> 8) & 0xFF);
            if (data != null) Array.Copy(data, 0, req, HeaderBytes, Math.Min(data.Length, BufferLength - HeaderBytes));
            return req;
        }

        /// 解析应答：校验报表 ID、命令回显、长度边界。任何一项不符都判定失败，绝不把错块当成对块。
        public static WireReply Parse(byte[] resp, byte cmd)
        {
            var r = new WireReply { Ok = false };
            if (resp == null || resp.Length < HeaderBytes) { r.Reason = "应答过短"; return r; }
            if (resp[0] != F75Proto.ReportId) { r.Reason = "报表 ID 不符"; return r; }
            r.Echo = resp[1];
            if (resp[1] != cmd) { r.Reason = "命令回显不符"; return r; }
            int declared = resp[6] | (resp[7] << 8);
            r.DeclaredLength = declared;
            if (declared < 0 || declared > BufferLength - HeaderBytes) { r.Reason = "长度越界"; return r; }
            r.Data = new byte[declared];
            Array.Copy(resp, HeaderBytes, r.Data, 0, declared);
            r.Ok = true;
            return r;
        }
    }
}
