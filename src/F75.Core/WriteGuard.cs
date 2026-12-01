// F75.Core — 写入护栏：持久化写入必须在核心层被阻断，而不是靠 UI 隐藏按钮
using System;

namespace F75.Core
{
    public sealed class PersistentWriteBlockedException : InvalidOperationException
    {
        public PersistentWriteBlockedException(string what)
            : base("持久化写入被核心层拒绝（未授权）：" + what) { }
    }

    /// 唯一的授权开关。默认关闭；只有显式调用 Authorize 并传入原因才允许一次写入窗口，
    /// 窗口结束立即回到拒绝状态。任何持久化写入入口都必须先过这里。
    public static class WriteGuard
    {
        static readonly object _lock = new object();
        static bool _authorized;
        static DateTime _expiry = DateTime.MinValue;
        static string _reason = "";

        public static bool IsAuthorized
        {
            get
            {
                lock (_lock)
                {
                    if (!_authorized) return false;
                    if (DateTime.UtcNow > _expiry) { _authorized = false; _reason = ""; return false; }
                    return true;
                }
            }
        }

        public static string Reason { get { lock (_lock) return _reason; } }

        /// 由显式用户确认调用；窗口默认 30 秒。
        public static void Authorize(string reason, int seconds = 30)
        {
            if (string.IsNullOrWhiteSpace(reason)) throw new ArgumentException("必须记录授权原因");
            lock (_lock)
            {
                _authorized = true;
                _expiry = DateTime.UtcNow.AddSeconds(seconds);
                _reason = reason;
            }
        }

        public static void Revoke() { lock (_lock) { _authorized = false; _reason = ""; } }

        public static void Require(string what)
        {
            if (!IsAuthorized) throw new PersistentWriteBlockedException(what + "（需要用户明确授权）");
        }
    }
}
