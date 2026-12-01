// F75.Core — 灯位布局：主键区与竖条灯区（R7.4 修正地址冲突）
using System;
using System.Collections.Generic;

namespace F75.Core.Protocol
{
    public static class LedLayout
    {
        /// 80 个按键的协议地址（R1.2 CSV，未改动）
        public static readonly int[] KeyIds = {
            0,12,18,24,30,36,42,48,54,60,66,72,78,
            1,7,13,19,25,31,37,43,49,55,61,67,73,79,85,
            2,8,14,20,26,32,38,44,50,56,62,68,74,80,86,
            3,9,15,21,27,33,39,45,51,57,63,69,81,87,
            4,10,16,22,28,34,40,46,52,58,64,70,82,88,
            5,11,17,35,53,59,77,83,89
        };

        public const int SlotCount = 126;

        /// 竖条灯 RGB 地址：**尚未确认**。
        /// R7.3 误用 1..11，与主键地址重叠 10 个（1,2,3,4,5,7,8,9,10,11），已撤回。
        /// 当前为空：竖条 RGB 功能暂停，仅保留 0x12 指示灯效。
        public static readonly int[] StripIds = new int[0];

        /// 126 槽中不属于 80 按键的地址（竖条候选），仅诊断使用
        public static readonly int[] CandidateNonKeySlots = BuildCandidates();

        static int[] BuildCandidates()
        {
            var keys = new HashSet<int>(KeyIds);
            var list = new List<int>();
            for (int i = 0; i < SlotCount; i++) if (!keys.Contains(i)) list.Add(i);
            return list.ToArray();
        }

        /// 地址冲突自检：主键区与竖条区交集必须为空
        public static int[] Overlap()
        {
            var keys = new HashSet<int>(KeyIds);
            var bad = new List<int>();
            foreach (var s in StripIds) if (keys.Contains(s)) bad.Add(s);
            return bad.ToArray();
        }

        public static bool IsValid()
        {
            if (Overlap().Length != 0) return false;
            foreach (var s in StripIds) if (s < 0 || s >= SlotCount) return false;
            foreach (var k in KeyIds) if (k < 0 || k >= SlotCount) return false;
            return true;
        }
    }
}
