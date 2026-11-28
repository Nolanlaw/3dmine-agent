using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Web.Script.Serialization;
using System.Windows.Automation;
using Accessibility;

internal static class Program
{
    private delegate bool EnumWindow(IntPtr hwnd, IntPtr context);
    [DllImport("user32.dll")] private static extern bool EnumWindows(EnumWindow fn, IntPtr context);
    [DllImport("user32.dll")] private static extern bool EnumChildWindows(IntPtr parent, EnumWindow fn, IntPtr context);
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
    [DllImport("user32.dll")] private static extern IntPtr GetThreadDesktop(uint thread);
    [DllImport("user32.dll")] private static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern int GetClassName(IntPtr hwnd, StringBuilder text, int maximum);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern bool GetUserObjectInformation(IntPtr handle, int index, StringBuilder text, int size, out int needed);
    [DllImport("kernel32.dll")] private static extern uint GetCurrentThreadId();
    [DllImport("oleacc.dll")]
    private static extern int AccessibleObjectFromWindow(IntPtr hwnd, uint objectId, ref Guid iid, [MarshalAs(UnmanagedType.Interface)] out IAccessible accessible);
    [DllImport("oleacc.dll")]
    private static extern int AccessibleChildren(IAccessible container, int start, int count, [Out, MarshalAs(UnmanagedType.LPArray, SizeParamIndex = 2)] object[] children, out int fetched);
    [DllImport("oleacc.dll", CharSet = CharSet.Unicode)]
    private static extern uint GetRoleText(uint role, StringBuilder text, uint maximum);

    private const int Limit = 1600;
    private static readonly List<Row> Rows = new List<Row>();
    private static readonly HashSet<string> Seen = new HashSet<string>(StringComparer.Ordinal);
    private static int failures;
    private static bool bounded;
    private static uint target;

    private sealed class Row
    {
        public string source { get; set; }
        public long hwnd { get; set; }
        public string windowClass { get; set; }
        public string path { get; set; }
        public string role { get; set; }
        public string name { get; set; }
    }

    private static string ObjectName(IntPtr handle)
    {
        var text = new StringBuilder(256);
        int needed;
        if (handle == IntPtr.Zero || !GetUserObjectInformation(handle, 2, text, text.Capacity * 2, out needed))
            throw new InvalidOperationException("cannot check desktop identity");
        return text.ToString();
    }

    private static string WindowClass(IntPtr hwnd)
    {
        var text = new StringBuilder(256);
        GetClassName(hwnd, text, text.Capacity);
        return text.ToString();
    }

    private static void Record(string source, IntPtr hwnd, string path, string role, string name, string windowClass = null)
    {
        string key = source + "|" + hwnd + "|" + path;
        if (Rows.Count < Limit && Seen.Add(key))
            Rows.Add(new Row { source = source, hwnd = hwnd.ToInt64(), windowClass = windowClass ?? WindowClass(hwnd), path = path,
                role = role, name = name == null ? "" : name.Substring(0, Math.Min(name.Length, 256)) });
    }

    private static void Uia(AutomationElement element, IntPtr hwnd, string path, int depth)
    {
        if (element == null) return;
        if (depth > 12 || Rows.Count >= Limit / 2) { bounded = true; return; }
        try
        {
            var current = element.Current;
            if (current.ProcessId != target) return;
            int windowValue = current.NativeWindowHandle;
            var window = windowValue == 0 ? hwnd : new IntPtr(unchecked((long)(uint)windowValue));
            string windowClass = String.IsNullOrEmpty(current.ClassName) ? null : current.ClassName;
            Record("UIA", window, path, current.ControlType == null ? "" : current.ControlType.ProgrammaticName,
                current.Name, windowClass);
            var walker = TreeWalker.RawViewWalker;
            var child = walker.GetFirstChild(element);
            for (int i = 0; child != null && i < 100 && Rows.Count < Limit / 2; ++i)
            {
                Uia(child, hwnd, path + "/" + i, depth + 1);
                child = walker.GetNextSibling(child);
            }
            if (child != null) bounded = true;
        }
        catch (ElementNotAvailableException) { ++failures; }
        catch (COMException) { ++failures; }
    }

    private static string Role(object value)
    {
        if (!(value is int)) return Convert.ToString(value, CultureInfo.InvariantCulture);
        var text = new StringBuilder(80);
        return GetRoleText((uint)(int)value, text, (uint)text.Capacity) == 0 ? value.ToString() : text.ToString();
    }

    private static void Msaa(IAccessible element, IntPtr hwnd, string path, int depth)
    {
        if (element == null) return;
        if (depth > 8 || Rows.Count >= Limit) { bounded = true; return; }
        try
        {
            Record("MSAA", hwnd, path, Role(element.get_accRole(0)), element.get_accName(0));
            int available = element.accChildCount;
            int count = Math.Min(80, available);
            if (count != available) bounded = true;
            if (count <= 0) return;
            object[] children = new object[count];
            int fetched;
            if (AccessibleChildren(element, 0, count, children, out fetched) < 0) { ++failures; return; }
            for (int i = 0; i < fetched && Rows.Count < Limit; ++i)
            {
                var nested = children[i] as IAccessible;
                string subpath = path + "/" + i;
                if (nested != null) Msaa(nested, hwnd, subpath, depth + 1);
                else if (children[i] is int)
                    Record("MSAA", hwnd, subpath, Role(element.get_accRole(children[i])), element.get_accName(children[i]));
            }
        }
        catch (COMException) { ++failures; }
        catch (ArgumentException) { ++failures; }
    }

    [MTAThread]
    private static int Main(string[] args)
    {
        if (args.Length != 3 || !UInt32.TryParse(args[0], out target) || target == 0) return 2;
        string desktop = ObjectName(GetThreadDesktop(GetCurrentThreadId()));
        if (!String.Equals(desktop, args[1], StringComparison.OrdinalIgnoreCase) || !desktop.StartsWith("Dmine-")) return 3;
        var roots = new List<IntPtr>();
        EnumWindows(delegate(IntPtr hwnd, IntPtr context) {
            uint pid;
            GetWindowThreadProcessId(hwnd, out pid);
            string kind = WindowClass(hwnd);
            if (pid == target && IsWindowVisible(hwnd) &&
                (kind.StartsWith("Afx:", StringComparison.Ordinal) || kind == "#32770")) roots.Add(hwnd);
            return true;
        }, IntPtr.Zero);
        if (roots.Count == 0) return 4;
        foreach (var root in roots)
        {
            try { Uia(AutomationElement.FromHandle(root), root, "0", 0); }
            catch (ElementNotAvailableException) { ++failures; }
            catch (COMException) { ++failures; }
        }
        foreach (var root in roots)
        {
            var windows = new List<IntPtr>();
            EnumChildWindows(root, delegate(IntPtr hwnd, IntPtr ignored) {
                uint pid;
                GetWindowThreadProcessId(hwnd, out pid);
                if (pid == target && IsWindowVisible(hwnd)) windows.Add(hwnd);
                if (windows.Count < 240) return true;
                bounded = true;
                return false;
            }, IntPtr.Zero);
            windows.Sort(delegate(IntPtr first, IntPtr second) {
                bool firstBcg = WindowClass(first).IndexOf("BCG", StringComparison.OrdinalIgnoreCase) >= 0;
                bool secondBcg = WindowClass(second).IndexOf("BCG", StringComparison.OrdinalIgnoreCase) >= 0;
                return secondBcg.CompareTo(firstBcg);
            });
            windows.Add(root);
            foreach (var hwnd in windows)
            {
                if (Rows.Count >= Limit) { bounded = true; break; }
                Guid iid = typeof(IAccessible).GUID;
                IAccessible accessible;
                if (AccessibleObjectFromWindow(hwnd, unchecked((uint)-4), ref iid, out accessible) >= 0)
                    Msaa(accessible, hwnd, "0", 0);
            }
        }
        var document = new { schema = "dmine-uia/v1", processId = target, desktop = desktop, failures = failures,
                             bounded = bounded, rows = Rows };
        var json = new JavaScriptSerializer { MaxJsonLength = 3 * 1024 * 1024 };
        using (var file = new StreamWriter(new FileStream(args[2], FileMode.CreateNew), new UTF8Encoding(false)))
            file.Write(json.Serialize(document));
        return 0;
    }
}
