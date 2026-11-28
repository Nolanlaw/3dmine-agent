using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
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
    [DllImport("user32.dll")] private static extern bool IsWindowEnabled(IntPtr hwnd);
    [DllImport("user32.dll")] private static extern IntPtr GetAncestor(IntPtr hwnd, uint flags);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern int GetWindowText(IntPtr hwnd, StringBuilder text, int maximum);
    [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr SendMessageTimeout(IntPtr hwnd, uint message, IntPtr wParam, IntPtr lParam,
                                                  uint flags, uint timeout, out IntPtr result);
    [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true, EntryPoint = "SendMessageTimeoutW")]
    private static extern IntPtr SendText(IntPtr hwnd, uint message, IntPtr wParam, string lParam,
                                         uint flags, uint timeout, out IntPtr result);
    [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true, EntryPoint = "SendMessageTimeoutW")]
    private static extern IntPtr ReadText(IntPtr hwnd, uint message, IntPtr wParam, StringBuilder lParam,
                                         uint flags, uint timeout, out IntPtr result);
    [DllImport("user32.dll", SetLastError = true)]
    private static extern bool PostMessage(IntPtr hwnd, uint message, IntPtr wParam, IntPtr lParam);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern int GetClassName(IntPtr hwnd, StringBuilder text, int maximum);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern bool GetUserObjectInformation(IntPtr handle, int index, StringBuilder text, int size, out int needed);
    [DllImport("kernel32.dll")] private static extern uint GetCurrentThreadId();
    [DllImport("kernel32.dll", SetLastError = true)] private static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
    [DllImport("kernel32.dll")] private static extern bool CloseHandle(IntPtr handle);
    [DllImport("kernel32.dll")] private static extern IntPtr VirtualAllocEx(IntPtr process, IntPtr address, UIntPtr size,
                                                                          uint type, uint protect);
    [DllImport("kernel32.dll")] private static extern bool VirtualFreeEx(IntPtr process, IntPtr address, UIntPtr size, uint type);
    [DllImport("kernel32.dll")] private static extern bool WriteProcessMemory(IntPtr process, IntPtr address, byte[] data,
                                                                             UIntPtr size, out UIntPtr written);
    [DllImport("kernel32.dll")] private static extern bool ReadProcessMemory(IntPtr process, IntPtr address, [Out] byte[] data,
                                                                            UIntPtr size, out UIntPtr read);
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
        public long root { get; set; }
        public bool nativeWindow { get; set; }
        public string toggleState { get; set; }
        internal AutomationElement Automation;
        internal IAccessible Accessible;
        internal int Child;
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

    private static Row Record(string source, IntPtr hwnd, string path, string role, string name, bool nativeWindow,
                              string windowClass = null)
    {
        string key = source + "|" + hwnd + "|" + path;
        var row = new Row { source = source, hwnd = hwnd.ToInt64(), windowClass = windowClass ?? WindowClass(hwnd), path = path,
            root = GetAncestor(hwnd, 2).ToInt64(), nativeWindow = nativeWindow,
            role = role, name = name == null ? "" : name.Substring(0, Math.Min(name.Length, 256)) };
        if (Rows.Count < Limit && Seen.Add(key)) Rows.Add(row);
        return row;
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
            var row = Record("UIA", window, path, current.ControlType == null ? "" : current.ControlType.ProgrammaticName,
                             current.Name, windowValue != 0, windowClass);
            row.Automation = element;
            if (current.ControlType == ControlType.CheckBox)
            {
                var toggle = Pattern<TogglePattern>(row, TogglePattern.Pattern);
                if (toggle != null) row.toggleState = toggle.Current.ToggleState.ToString();
            }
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
            Record("MSAA", hwnd, path, Role(element.get_accRole(0)), element.get_accName(0), depth == 0).Accessible = element;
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
                {
                    var row = Record("MSAA", hwnd, subpath, Role(element.get_accRole(children[i])),
                                     element.get_accName(children[i]), false);
                    row.Accessible = element;
                    row.Child = (int)children[i];
                }
            }
        }
        catch (COMException) { ++failures; }
        catch (ArgumentException) { ++failures; }
    }

    private static bool Owned(IntPtr hwnd)
    {
        uint pid;
        uint thread = GetWindowThreadProcessId(hwnd, out pid);
        return thread != 0 && pid == target &&
               String.Equals(ObjectName(GetThreadDesktop(thread)), ObjectName(GetThreadDesktop(GetCurrentThreadId())),
                             StringComparison.OrdinalIgnoreCase);
    }

    private static List<IntPtr> Roots()
    {
        var roots = new List<IntPtr>();
        EnumWindows(delegate(IntPtr hwnd, IntPtr context) {
            uint pid;
            GetWindowThreadProcessId(hwnd, out pid);
            string kind = WindowClass(hwnd);
            if (pid == target && IsWindowVisible(hwnd) &&
                (kind.StartsWith("Afx:", StringComparison.Ordinal) || kind == "#32770")) roots.Add(hwnd);
            return true;
        }, IntPtr.Zero);
        return roots;
    }

    private static void Observe(List<IntPtr> roots)
    {
        Rows.Clear();
        Seen.Clear();
        failures = 0;
        bounded = false;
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
    }

    private static void Write(string path, object document, JavaScriptSerializer json)
    {
        using (var file = new StreamWriter(new FileStream(path, FileMode.CreateNew), new UTF8Encoding(false)))
            file.Write(json.Serialize(document));
    }

    public sealed class ActionRequest
    {
        public long revision { get; set; }
        public long root { get; set; }
        public long modal { get; set; }
        public string modalTitle { get; set; }
        public ModalIdentity[] modals { get; set; }
        public long hwnd { get; set; }
        public string source { get; set; }
        public string path { get; set; }
        public string windowClass { get; set; }
        public string name { get; set; }
        public string role { get; set; }
        public string verb { get; set; }
        public string text { get; set; }
        public int index { get; set; }
        public string key { get; set; }
        public string expected { get; set; }
        public string nextModal { get; set; }
    }

    public sealed class ModalIdentity
    {
        public long hwnd { get; set; }
        public string title { get; set; }
    }

    private static string Caption(IntPtr hwnd)
    {
        var text = new StringBuilder(512);
        GetWindowText(hwnd, text, text.Capacity);
        return text.ToString();
    }

    private static List<IntPtr> Modals(List<IntPtr> roots)
    {
        return roots.FindAll(hwnd => WindowClass(hwnd) == "#32770");
    }

    private static bool SameModal(List<IntPtr> modals, ActionRequest action)
    {
        if (action.modals == null || modals.Count != action.modals.Length) return false;
        foreach (var modal in modals)
            if (!Array.Exists(action.modals, item => item.hwnd == modal.ToInt64() && item.title == Caption(modal)))
                return false;
        return action.modal == 0 ? modals.Count == 0 : modals.Exists(
            modal => modal.ToInt64() == action.modal && Caption(modal) == action.modalTitle);
    }

    private static Row Target(ActionRequest action, bool checkName)
    {
        var matches = Rows.FindAll(row => row.hwnd == action.hwnd && row.root == action.root &&
            row.source == action.source && row.path == action.path && row.windowClass == action.windowClass &&
            row.role == action.role && (!checkName || row.name == action.name));
        return matches.Count == 1 ? matches[0] : null;
    }

    private static T Pattern<T>(Row row, AutomationPattern id) where T : class
    {
        object value;
        return row.Automation != null && row.Automation.TryGetCurrentPattern(id, out value) ? value as T : null;
    }

    private static long Message(IntPtr hwnd, uint message, int wParam, IntPtr lParam)
    {
        IntPtr result;
        if (!Owned(hwnd) || SendMessageTimeout(hwnd, message, new IntPtr(wParam), lParam, 0x23, 1500, out result) == IntPtr.Zero)
            throw new InvalidOperationException("control message failed or timed out");
        return result.ToInt64();
    }

    private static void QueueKey(IntPtr hwnd, uint message, int key, int flags)
    {
        if (!Owned(hwnd) || !PostMessage(hwnd, message, new IntPtr(key), new IntPtr(flags)))
            throw new InvalidOperationException("could not queue message to owned control");
    }

    private static string TextValue(IntPtr hwnd)
    {
        var text = new StringBuilder(1025);
        IntPtr result;
        if (ReadText(hwnd, 0x000D, new IntPtr(text.Capacity), text, 0x23, 1500, out result) == IntPtr.Zero)
            throw new InvalidOperationException("text readback timed out");
        return text.ToString();
    }

    private static string DateValue(IntPtr hwnd, string value)
    {
        // DTM_* messages are above WM_USER, so User32 does not marshal SYSTEMTIME.
        var size = new UIntPtr(16);
        var data = new byte[16];
        using (var buffer = new MemoryStream(data))
        using (var writer = new BinaryWriter(buffer))
        {
            if (value != null)
            {
                var date = DateTime.ParseExact(value, "yyyy-MM-dd", CultureInfo.InvariantCulture);
                foreach (int part in new [] { date.Year, date.Month, (int)date.DayOfWeek, date.Day, 0, 0, 0, 0 })
                    writer.Write((ushort)part);
            }
        }
        if (!Owned(hwnd) || !String.Equals(WindowClass(hwnd), "SysDateTimePick32", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("target is not a native date control");
        IntPtr process = OpenProcess(0x0038, false, target); // VM_OPERATION | VM_READ | VM_WRITE
        if (process == IntPtr.Zero) throw new InvalidOperationException("could not open date control process");
        IntPtr remote = IntPtr.Zero;
        bool pending = false;
        try
        {
            remote = VirtualAllocEx(process, IntPtr.Zero, size, 0x3000, 0x04); // read/write data only
            if (remote == IntPtr.Zero) throw new InvalidOperationException("could not marshal SYSTEMTIME");
            UIntPtr count;
            if (value != null)
            {
                if (!WriteProcessMemory(process, remote, data, size, out count) || count != size)
                    throw new InvalidOperationException("could not marshal SYSTEMTIME");
                pending = true;
                long changed = Message(hwnd, 0x1002, 0, remote);
                pending = false;
                if (changed == 0) throw new InvalidOperationException("date control rejected SYSTEMTIME");
            }
            pending = true;
            long read = Message(hwnd, 0x1001, 0, remote);
            pending = false;
            if (read != 0 || !ReadProcessMemory(process, remote, data, size, out count) || count != size)
                throw new InvalidOperationException("could not read SYSTEMTIME");
            return new DateTime(BitConverter.ToUInt16(data, 0), BitConverter.ToUInt16(data, 2),
                                BitConverter.ToUInt16(data, 6)).ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
        }
        finally
        {
            // A timed-out recipient can still hold the pointer. The session owner retires it.
            if (!pending && remote != IntPtr.Zero) VirtualFreeEx(process, remote, UIntPtr.Zero, 0x8000);
            CloseHandle(process);
        }
    }

    private static string Apply(Row row, ActionRequest action)
    {
        IntPtr hwnd = new IntPtr(row.hwnd);
        if (!Owned(hwnd) || !IsWindowVisible(hwnd) || !IsWindowEnabled(hwnd) ||
            row.Automation != null && !row.Automation.Current.IsEnabled)
            throw new ArgumentException("control unavailable");
        switch (action.verb)
        {
            case "invoke":
                var invoke = Pattern<InvokePattern>(row, InvokePattern.Pattern);
                if (invoke != null) { invoke.Invoke(); return "UIA.Invoke"; }
                if (row.Accessible != null) { row.Accessible.accDoDefaultAction(row.Child); return "MSAA.DefaultAction"; }
                break;
            case "set_value":
                var value = Pattern<ValuePattern>(row, ValuePattern.Pattern);
                if (value != null && !value.Current.IsReadOnly) { value.SetValue(action.text); return "UIA.SetValue"; }
                break;
            case "select":
                var selection = Pattern<SelectionItemPattern>(row, SelectionItemPattern.Pattern);
                if (selection != null) { selection.Select(); return "UIA.Select"; }
                break;
            case "toggle":
                var toggle = Pattern<TogglePattern>(row, TogglePattern.Pattern);
                if (toggle != null) { toggle.Toggle(); return "UIA.Toggle"; }
                break;
            case "expand":
            case "collapse":
                var expand = Pattern<ExpandCollapsePattern>(row, ExpandCollapsePattern.Pattern);
                if (expand != null)
                {
                    if (action.verb == "expand") expand.Expand();
                    else expand.Collapse();
                    return "UIA.ExpandCollapse";
                }
                break;
        }
        if (!row.nativeWindow) return null;
        string kind = WindowClass(hwnd);
        if ((action.verb == "invoke" || action.verb == "click") && kind == "Button")
        {
            QueueKey(hwnd, 0x00F5, 0, 0);
            return "Win32.BM_CLICK";
        }
        if ((action.verb == "set_value" || action.verb == "set_text") &&
            (kind == "Edit" || kind.StartsWith("RichEdit", StringComparison.OrdinalIgnoreCase)))
        {
            IntPtr result;
            if (SendText(hwnd, 0x000C, IntPtr.Zero, action.text, 0x23, 1500, out result) == IntPtr.Zero ||
                result == IntPtr.Zero) throw new InvalidOperationException("control rejected text");
            return "Win32.WM_SETTEXT";
        }
        if (action.verb == "set_combo" && kind == "ComboBox")
        {
            if (Message(hwnd, 0x014E, action.index, IntPtr.Zero) < 0) throw new ArgumentException("combo index unavailable");
            return "Win32.CB_SETCURSEL";
        }
        if (action.verb == "set_tab" && kind == "SysTabControl32")
        {
            if (action.index >= Message(hwnd, 0x1304, 0, IntPtr.Zero)) throw new ArgumentException("tab index unavailable");
            Message(hwnd, 0x130C, action.index, IntPtr.Zero);
            return "Win32.TCM_SETCURSEL";
        }
        if (action.verb == "set_date" && kind == "SysDateTimePick32")
        {
            if (DateValue(hwnd, action.text) != action.text) throw new InvalidOperationException("date readback differs");
            return "Win32.DTM_SETSYSTEMTIME";
        }
        if (action.verb == "key")
        {
            var keys = new Dictionary<string, int> { { "Enter", 0x0D }, { "Escape", 0x1B }, { "Tab", 9 }, { "Space", 0x20 },
                { "Left", 0x25 }, { "Up", 0x26 }, { "Right", 0x27 }, { "Down", 0x28 } };
            int key;
            if (action.key == null || !keys.TryGetValue(action.key, out key)) throw new ArgumentException("unsupported key");
            QueueKey(hwnd, 0x0100, key, 1);
            QueueKey(hwnd, 0x0101, key, unchecked((int)0xc0000001));
            return "Win32.WM_KEYDOWN/WM_KEYUP";
        }
        return null;
    }

    private static object Readback(Row row, ActionRequest action, string backend)
    {
        IntPtr hwnd = new IntPtr(row.hwnd);
        switch (action.verb)
        {
            case "set_value":
            case "set_text":
                return backend == "UIA.SetValue" ? Pattern<ValuePattern>(row, ValuePattern.Pattern).Current.Value : TextValue(hwnd);
            case "set_combo": return Message(hwnd, 0x0147, 0, IntPtr.Zero);
            case "set_tab": return Message(hwnd, 0x130B, 0, IntPtr.Zero);
            case "set_date": return DateValue(hwnd, null);
            case "select": return Pattern<SelectionItemPattern>(row, SelectionItemPattern.Pattern).Current.IsSelected;
            case "toggle": return Pattern<TogglePattern>(row, TogglePattern.Pattern).Current.ToggleState.ToString();
            case "expand":
            case "collapse":
                return Pattern<ExpandCollapsePattern>(row, ExpandCollapsePattern.Pattern).Current.ExpandCollapseState.ToString();
            default: return new { row.hwnd, row.name, row.role, enabled = IsWindowEnabled(hwnd), title = Caption(new IntPtr(row.root)) };
        }
    }

    private static bool Matches(ActionRequest action, object observed, string previousToggle)
    {
        switch (action.verb)
        {
            case "set_value":
            case "set_text":
            case "set_date": return Equals(observed, action.text);
            case "set_combo":
            case "set_tab": return Equals(observed, (long)action.index);
            case "select": return Equals(observed, true);
            case "toggle": return observed is string && !Equals(observed, previousToggle);
            case "expand": return Equals(observed, "Expanded");
            case "collapse": return Equals(observed, "Collapsed");
            default: return observed != null;
        }
    }

    private static object Act(ActionRequest action, List<IntPtr> roots)
    {
        const string blocked = "MODAL_INTERCEPTED";
        string status = "STALE_UI_REVISION", backend = null, error = null;
        object observed = null;
        var root = new IntPtr(action.root);
        var before = Modals(roots);
        if (!SameModal(before, action) || action.modal != 0 && action.root != action.modal) status = blocked;
        else if (roots.Contains(root) && Owned(root))
        {
            Observe(new List<IntPtr> { root });
            var row = Target(action, true);
            if (row != null && SameModal(Modals(Roots()), action))
            {
                try
                {
                    string previousToggle = null;
                    if (action.verb == "toggle")
                    {
                        var toggle = Pattern<TogglePattern>(row, TogglePattern.Pattern);
                        if (toggle != null) previousToggle = toggle.Current.ToggleState.ToString();
                    }
                    backend = Apply(row, action);
                    status = backend == null ? "UNSUPPORTED" : "POSTCONDITION_FAILED";
                    if (backend != null)
                    {
                        for (int attempt = 0; attempt < 24; ++attempt)
                        {
                            Thread.Sleep(80);
                            var after = Roots();
                            var modals = Modals(after);
                            var added = modals.FindAll(hwnd => !before.Contains(hwnd));
                            if (added.Count > 0)
                            {
                                var next = added[0];
                                observed = new { hwnd = next.ToInt64(), title = Caption(next) };
                                status = added.Count == 1 && action.expected == "modal" &&
                                    Caption(next) == action.nextModal ? "OK" : blocked;
                                break;
                            }
                            if (action.expected == "closed" && !after.Contains(root))
                            {
                                observed = new { closed = action.root };
                                status = "OK";
                                break;
                            }
                            if (action.expected == "target" && after.Contains(root) && SameModal(modals, action))
                            {
                                Observe(new List<IntPtr> { root });
                                var read = Target(action, false);
                                if (read == null) break;
                                observed = Readback(read, action, backend);
                                if (Matches(action, observed, previousToggle)) status = "OK";
                                break;
                            }
                        }
                    }
                }
                catch (ArgumentException ex) { error = ex.GetType().Name; status = "INVALID"; }
                catch (Exception ex) { error = ex.GetType().Name; status = "OUTCOME_UNKNOWN"; }
            }
        }
        var following = Modals(Roots()).ConvertAll(hwnd => new { hwnd = hwnd.ToInt64(), title = Caption(hwnd) });
        return new { status = status, backend = backend, observed = observed, modals = following, error = error,
                     consumedRevision = action.revision };
    }

    [MTAThread]
    private static int Main(string[] args)
    {
        bool acting = args.Length == 5 && args[3] == "--act";
        if ((!acting && args.Length != 3) || !UInt32.TryParse(args[0], out target) || target == 0) return 2;
        string desktop = ObjectName(GetThreadDesktop(GetCurrentThreadId()));
        Guid suffix;
        if (!String.Equals(desktop, args[1], StringComparison.OrdinalIgnoreCase) || desktop.Length != 38 ||
            !desktop.StartsWith("Dmine-", StringComparison.Ordinal) ||
            !Guid.TryParseExact(desktop.Substring(6), "N", out suffix)) return 3;
        var roots = Roots();
        if (roots.Count == 0) return 4;
        var json = new JavaScriptSerializer { MaxJsonLength = 3 * 1024 * 1024, RecursionLimit = 16 };
        if (acting)
        {
            if (args[4].Length > 8192) return 2;
            var action = json.Deserialize<ActionRequest>(args[4]);
            if (action == null || action.revision <= 0 || action.hwnd <= 0 || action.root <= 0 ||
                (action.expected != "target" && action.expected != "closed" && action.expected != "modal") ||
                (action.expected == "modal") != !String.IsNullOrEmpty(action.nextModal)) return 2;
            var receipt = Act(action, roots);
            Write(args[2], new { schema = "dmine-uia-action/v1", processId = target, desktop = desktop, action = receipt }, json);
        }
        else
        {
            Observe(roots);
            var modals = Modals(roots).ConvertAll(hwnd => new { hwnd = hwnd.ToInt64(), title = Caption(hwnd) });
            Write(args[2], new { schema = "dmine-uia/v1", processId = target, desktop = desktop, failures = failures,
                                bounded = bounded, rows = Rows, modals = modals }, json);
        }
        return 0;
    }
}
