#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <commctrl.h>
#include <sddl.h>
#include <strsafe.h>
#include <cstdint>
#include <cmath>
#include <cstdio>
#include <cwchar>
#include <cstring>
#include <string>
#include <memory>

namespace {
constexpr uint32_t magic = 0x324d4441;
enum Action : uint32_t { Inspect = 1, Probe = 2, Open = 3, ZoomBack = 4,
                         TestModal = 5, CloseTestModal = 6, Capture = 7, ShortZoom = 8,
                         FitWorld = 9, SolidGeometry = 10, TopicCommand = 11,
                         TopicGeometry = 12, BlockReport = 13, SaveTopicStrings = 14,
                         RunCommand = 15, SaveActive = 16, Inventory = 17,
                         DirectReserves = 18, ReserveCells = 19, RunDraftCommand = 20 };
enum Status : uint32_t { Ok, Invalid, Busy, Stale, Modal, Unsupported, Failed, Unknown, PolicyRestricted };
struct CommandEntry { const char* key; const char* command; bool restricted; };
constexpr CommandEntry command_entries[] = {
#include "build/commands.inc"
};
struct Request {
    uint32_t signature, action;
    uint64_t revision;
    char argument[64];
};
struct Reply {
    uint32_t signature, status;
    uint64_t revision, window;
    uint32_t ui_thread, flags;
    wchar_t title[256];
};
static_assert(sizeof(Request) == 80 && sizeof(Reply) == 544, "pipe wire layout");
struct Job {
    Request input;
    Reply output;
    HANDLE ready;
    volatile LONG references, started;
};

HMODULE self;
DWORD load_thread;
UINT initialize_message, execute_message;
HANDLE initialized;
HHOOK cbt;
struct Dialog {
    HWND window;
    wchar_t title[256];
};
HWND frame;
Dialog modal_windows[32];
unsigned int modal_count;
bool modal_overflow;
bool draft_dispatch;
HWND test_modal;
uint64_t revision = 1;
wchar_t work_path[MAX_PATH], frame_title[256];
SRWLOCK state = SRWLOCK_INIT;
Job* active_job;
Job* queued;
using FrameGetter = HWND (*)();
using ObjectGetter = void* (*)();
using ViewWindowGetter = HWND (*)(void*);
using ViewUpdate = void (*)(void*);
using ViewFit = void (*)(void*, void*);
using StringConstructor = void* (*)(void*);
using StringFormat = void (*)(void*, const char*, ...);
using StringDestructor = void (*)(void*);
using Command = void (*)(void*);
using FileOpen = void (*)(const void*, void*);
FrameGetter get_frame;
ObjectGetter get_view, get_database;
ViewWindowGetter get_view_window;
ViewUpdate force_update;
ViewFit fit_world;
StringConstructor make_string;
StringFormat format_string;
StringDestructor destroy_string;
Command command, short_command;
FileOpen open_file;
bool block_report_symbol;

template<class T> T lookup(HMODULE module, const char* name) {
    return reinterpret_cast<T>(GetProcAddress(module, name));
}

bool image_is(HMODULE module, DWORD stamp, DWORD size) {
    if (!module) return false;
    const auto* base = reinterpret_cast<const BYTE*>(module);
    const auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return false;
    const auto* pe = reinterpret_cast<const IMAGE_NT_HEADERS64*>(base + dos->e_lfanew);
    return pe->Signature == IMAGE_NT_SIGNATURE && pe->FileHeader.TimeDateStamp == stamp &&
           pe->OptionalHeader.SizeOfImage == size;
}

bool bind_vendor() {
    HMODULE mine = GetModuleHandleW(L"MineApi.dll"), mfc = GetModuleHandleW(L"mfc100.dll");
    if (!image_is(mine, 0x59fffd26, 0xd000) || !image_is(mfc, 0x4d5f1435, 0x55d000)) return false;
    HMODULE hoops = GetModuleHandleW(L"MineHoops.dll");
    if (image_is(hoops, 0x5a00015f, 0x170000)) {
        get_view_window = lookup<ViewWindowGetter>(hoops, "?GetWindowHandle@HBaseView@@QEAAPEAXXZ");
        force_update = lookup<ViewUpdate>(hoops, "?ForceUpdate@HBaseView@@UEAAXXZ");
        fit_world = lookup<ViewFit>(hoops, "?FitWorld@HBaseView@@UEAAXPEAVHPoint@@@Z");
    }
    get_frame = lookup<FrameGetter>(mine, "?GetMainFrameHandle@AppClient@@SAPEAUHWND__@@XZ");
    get_view = lookup<ObjectGetter>(mine, "?GetActiveHView@AppClient@@SAPEAVHBaseView@@XZ");
    get_database = lookup<ObjectGetter>(mine, "?GetActiveDbDatabase@AppClient@@SAPEAVAcDatabase@@XZ");
    // VisualMine's ANSI CString default constructor, Format and destructor.
    make_string = lookup<StringConstructor>(mfc, MAKEINTRESOURCEA(316));
    format_string = lookup<StringFormat>(mfc, MAKEINTRESOURCEA(4124));
    destroy_string = lookup<StringDestructor>(mfc, MAKEINTRESOURCEA(889));
    command = lookup<Command>(mine, "?RunCommand@AppClient@@SAXV?$CStringT@DV?$StrTraitMFC_DLL@DV?$ChTraitsCRT@D@ATL@@@@@ATL@@@Z");
    short_command = lookup<Command>(mine, "?RunCommandByShortName@AppClient@@SAXV?$CStringT@DV?$StrTraitMFC_DLL@DV?$ChTraitsCRT@D@ATL@@@@@ATL@@@Z");
    open_file = lookup<FileOpen>(mine, "?OpenFile@AppClient@@SAXAEBV?$CStringT@DV?$StrTraitMFC_DLL@DV?$ChTraitsCRT@D@ATL@@@@@ATL@@PEAVAcDatabase@@@Z");
    block_report_symbol = GetProcAddress(mine, MAKEINTRESOURCEA(45)) != nullptr;
    return get_frame && get_view && get_database && make_string && format_string && destroy_string && command && short_command && open_file;
}

void snapshot(Reply& reply, Status status) {
    AcquireSRWLockShared(&state);
    reply.signature = magic;
    reply.status = status;
    reply.revision = revision;
    reply.window = reinterpret_cast<uint64_t>(modal_count ? modal_windows[modal_count - 1].window : frame);
    reply.ui_thread = load_thread;
    reply.flags = modal_count || modal_overflow ? 1u : 0u;
    if (block_report_symbol) reply.flags |= 2u;
    if (draft_dispatch) reply.flags |= 4u;
    if (modal_count) StringCchCopyW(reply.title, ARRAYSIZE(reply.title), modal_windows[modal_count - 1].title);
    else StringCchCopyW(reply.title, ARRAYSIZE(reply.title), frame_title);
    ReleaseSRWLockShared(&state);
}

void complete(Job* job, Status status, uint32_t flags = 0) {
    if (WaitForSingleObject(job->ready, 0) == WAIT_OBJECT_0) return;
    snapshot(job->output, status);
    job->output.flags |= flags;
    SetEvent(job->ready);
}

void release(Job* job) {
    if (InterlockedDecrement(&job->references) == 0) {
        CloseHandle(job->ready);
        HeapFree(GetProcessHeap(), 0, job);
    }
}

LRESULT CALLBACK watch_modal(int code, WPARAM wparam, LPARAM lparam) {
    HWND window = reinterpret_cast<HWND>(wparam);
    if (code == HCBT_CREATEWND) {
        auto* create = reinterpret_cast<CBT_CREATEWNDW*>(lparam)->lpcs;
        auto kind = create->lpszClass;
        bool dialog = kind && (IS_INTRESOURCE(kind) ? reinterpret_cast<ULONG_PTR>(kind) == 32770 : wcscmp(kind, L"#32770") == 0);
        if (dialog && !(create->style & WS_CHILD)) {
            AcquireSRWLockExclusive(&state);
            if (modal_count < ARRAYSIZE(modal_windows)) {
                auto& modal = modal_windows[modal_count++];
                modal.window = window;
                if (create->lpszName && !IS_INTRESOURCE(create->lpszName))
                    StringCchCopyW(modal.title, ARRAYSIZE(modal.title), create->lpszName);
                else modal.title[0] = 0;
            } else {
                modal_overflow = true;
            }
            ++revision;
            if (active_job && active_job->input.action == TestModal) test_modal = window;
            ReleaseSRWLockExclusive(&state);
            if (active_job) complete(active_job, Modal);
        }
    } else if (code == HCBT_DESTROYWND) {
        AcquireSRWLockExclusive(&state);
        for (unsigned int index = 0; index < modal_count; ++index) {
            if (modal_windows[index].window != window) continue;
            for (unsigned int next = index + 1; next < modal_count; ++next)
                modal_windows[next - 1] = modal_windows[next];
            --modal_count;
            ++revision;
            if (window == test_modal) test_modal = nullptr;
            break;
        }
        ReleaseSRWLockExclusive(&state);
    }
    return CallNextHookEx(cbt, code, wparam, lparam);
}

bool work_file(const char* name, wchar_t (&path)[MAX_PATH]) {
    const auto size = strnlen_s(name, 64);
    if (!size || size == 64 || name[0] == '.') return false;
    wchar_t leaf[64] = {};
    for (size_t i = 0; i < size; ++i) {
        const char ch = name[i];
        if (!(ch >= 'a' && ch <= 'z') && !(ch >= 'A' && ch <= 'Z') && !(ch >= '0' && ch <= '9') &&
            ch != '_' && ch != '-' && ch != '.') return false;
        leaf[i] = static_cast<wchar_t>(ch);
    }
    const std::wstring stem(leaf, wcscspn(leaf, L"."));
    for (const wchar_t* device : {L"CON", L"PRN", L"AUX", L"NUL"})
        if (_wcsicmp(stem.c_str(), device) == 0) return false;
    if (stem.size() == 4 && stem[3] >= L'1' && stem[3] <= L'9' &&
        (_wcsnicmp(stem.c_str(), L"COM", 3) == 0 || _wcsnicmp(stem.c_str(), L"LPT", 3) == 0)) return false;
    return SUCCEEDED(StringCchPrintfW(path, ARRAYSIZE(path), L"%s\\%s", work_path, leaf));
}

bool emit(HANDLE handle, const void* data, DWORD size) {
    DWORD written = 0;
    return WriteFile(handle, data, size, &written, nullptr) && written == size;
}

struct Vc10Point { double x, y, z; };
template<class T> struct Vc10Vector { T* first; T* last; T* capacity; };
struct ReserveHeader {
    uint32_t magic, vertices, triangles;
    int method;
    double nominal_density;
    char density[64], category[64], ore[64], grade[64];
};
static_assert(sizeof(Vc10Point) == 24 && sizeof(Vc10Vector<Vc10Point>) == 24 && sizeof(ReserveHeader) == 280,
              "frozen VC10 data layout");
using ReserveCall = bool (*)(void*, const Vc10Vector<Vc10Point>&, const Vc10Vector<int>&, const int&,
                            const double&, const void*, const void*, const void*, const void*,
                            double&, double&, double&, Vc10Vector<double>&);
using Vc10Alloc = void* (*)(size_t);
using Vc10Free = void (*)(void*);
using ArraySetAtGrow = void (*)(void*, ptrdiff_t, const void*);

struct LegacyString {
    void* instance = nullptr;
    explicit LegacyString(const char* value) {
        make_string(&instance);
        format_string(&instance, "%s", value);
    }
    ~LegacyString() { destroy_string(&instance); }
};

bool physical_file(const wchar_t* path);

bool read_exact(HANDLE handle, void* bytes, DWORD length) {
    DWORD read = 0;
    return ReadFile(handle, bytes, length, &read, nullptr) && read == length;
}

bool direct_reserves(const wchar_t* output, uint32_t& flags) {
    flags = 0x100;
    auto mine = GetModuleHandleW(L"MineApi.dll");
    auto mfc = GetModuleHandleW(L"mfc100.dll");
    if (!image_is(GetModuleHandleW(nullptr), 0x5a000d27, 0xc1000) ||
        !image_is(GetModuleHandleW(L"MineBlock.dll"), 0x5a000cc8, 0x155000) ||
        !image_is(GetModuleHandleW(L"msvcr100.dll"), 0x4df2bcac, 0xd2000)) return false;
    auto call = lookup<ReserveCall>(mine, MAKEINTRESOURCEA(45));
    auto alloc = lookup<Vc10Alloc>(mfc, MAKEINTRESOURCEA(1272));
    auto free = lookup<Vc10Free>(mfc, MAKEINTRESOURCEA(1274));
    auto make_array = lookup<StringConstructor>(mfc, MAKEINTRESOURCEA(857));
    auto set_at_grow = lookup<ArraySetAtGrow>(mfc, MAKEINTRESOURCEA(11775));
    auto destroy_array = lookup<StringDestructor>(mfc, MAKEINTRESOURCEA(1245));
    auto database = get_database();
    if (!call || !alloc || !free || !make_array || !set_at_grow || !destroy_array || !database) return false;
    flags = 0x200;
    std::wstring input(output, wcsrchr(output, L'.'));
    input += L".res";
    if (!physical_file(input.c_str())) return false;
    auto file = CreateFileW(input.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING,
                            FILE_FLAG_OPEN_REPARSE_POINT, nullptr);
    if (file == INVALID_HANDLE_VALUE) return false;
    auto close_handle = [](void* ptr) { CloseHandle(ptr); };
    std::unique_ptr<void, decltype(close_handle)> owned_file(file, close_handle);
    LARGE_INTEGER length = {};
    ReserveHeader header = {};
    if (!GetFileSizeEx(file, &length) || !read_exact(file, &header, sizeof(header)) ||
        header.magic != 0x31535244 || header.vertices < 4 || header.vertices > 100000 ||
        header.triangles < 4 || header.triangles > 100000 || header.method < 0 || header.method > 2 ||
        !std::isfinite(header.nominal_density) || header.nominal_density <= 0 || header.nominal_density > 30) return false;
    for (auto* field : {header.density, header.category, header.ore, header.grade})
        if (!field[0] || strnlen_s(field, 64) == 64) return false;
    const auto point_bytes = header.vertices * sizeof(Vc10Point), face_bytes = header.triangles * 4 * sizeof(int);
    if (length.QuadPart != static_cast<LONGLONG>(sizeof(header) + point_bytes + face_bytes)) return false;
    std::unique_ptr<void, Vc10Free> point_memory(alloc(point_bytes), free), face_memory(alloc(face_bytes), free);
    auto points = static_cast<Vc10Point*>(point_memory.get());
    auto faces = static_cast<int*>(face_memory.get());
    if (!points || !faces || !read_exact(file, points, static_cast<DWORD>(point_bytes)) ||
        !read_exact(file, faces, static_cast<DWORD>(face_bytes))) return false;
    for (auto* p = points; p < points + header.vertices; ++p)
        if (!std::isfinite(p->x) || !std::isfinite(p->y) || !std::isfinite(p->z)) return false;
    for (uint32_t i = 0; i < header.triangles * 4; ++i)
        if (i % 4 == 0 ? faces[i] != 3 : faces[i] < 0 || static_cast<uint32_t>(faces[i]) >= header.vertices) return false;

    flags = 0x300;
    Vc10Vector<Vc10Point> vertices = {points, points + header.vertices, points + header.vertices};
    Vc10Vector<int> topology = {faces, faces + header.triangles * 4, faces + header.triangles * 4};
    Vc10Vector<double> grades = {};
    double volume = 0, ore = 0, waste = 0, grade = 0;
    try {
        LegacyString density_field(header.density), category_field(header.category), ore_label(header.ore);
        LegacyString grade_field(header.grade);
        alignas(8) unsigned char fields[40] = {};
        make_array(fields);
        std::unique_ptr<void, StringDestructor> owned_fields(fields, destroy_array);
        set_at_grow(fields, 0, &grade_field.instance);
        flags = 0x400;
        const bool ok = call(database, vertices, topology, header.method, header.nominal_density,
                             &density_field.instance, &category_field.instance, &ore_label.instance, fields,
                             volume, ore, waste, grades);
        std::unique_ptr<void, Vc10Free> owned_grades(grades.first, free);
        if (!ok) return false;
        flags = 0x500;
        if (!grades.first || grades.last != grades.first + 1 || !std::isfinite(*grades.first)) return false;
        grade = *grades.first;
    } catch (...) {
        if (grades.first) free(grades.first);
        return false;
    }
    flags = 0x600;
    if (!std::isfinite(volume) || !std::isfinite(ore) || !std::isfinite(waste) || volume <= 0 || ore < 0 || waste < 0)
        return false;
    char json[512];
    const int bytes = sprintf_s(json, "{\"schema\":\"dmine-reserves/v1\",\"volume_m3\":%.17g,"
        "\"ore_tonnes\":%.17g,\"other_tonnes\":%.17g,\"grade_percent\":%.17g,\"metal_tonnes\":%.17g}",
        volume, ore, waste, grade, ore * grade / 100);
    if (bytes <= 0) return false;
    auto result = CreateFileW(output, GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (result == INVALID_HANDLE_VALUE) return false;
    bool written = emit(result, json, bytes) && FlushFileBuffers(result);
    CloseHandle(result);
    return written;
}

bool capture(const wchar_t* path) {
    auto* view = get_view();
    if (!view || !get_view_window || !force_update) return false;
    HWND window = get_view_window(view);
    if (!IsChild(frame, window) || !IsWindowVisible(window)) return false;
    force_update(view);
    RECT rect;
    if (!GetClientRect(window, &rect) || rect.right < 16 || rect.bottom < 16 ||
        rect.right > 4096 || rect.bottom > 4096) return false;
    HDC src = GetDC(window), copy = CreateCompatibleDC(src);
    BITMAPINFO info = {};
    auto& header = info.bmiHeader;
    header.biSize = sizeof(header);
    header.biWidth = rect.right;
    header.biHeight = -rect.bottom;
    header.biPlanes = 1;
    header.biBitCount = 32;
    DWORD bytes = static_cast<DWORD>(rect.right * rect.bottom * 4);
    void* pixels = nullptr;
    HBITMAP bitmap = CreateDIBSection(src, &info, DIB_RGB_COLORS, &pixels, nullptr, 0);
    bool ok = false;
    if (src && copy && bitmap) {
        auto previous = SelectObject(copy, bitmap);
        if (previous && BitBlt(copy, 0, 0, rect.right, rect.bottom, src, 0, 0, SRCCOPY)) {
            GdiFlush();
            auto* data = static_cast<const DWORD*>(pixels);
            bool varied = false;
            for (DWORD index = 1; index < bytes / 4 && !varied; ++index)
                varied = ((data[index] ^ data[0]) & 0xffffff) != 0;
            wchar_t partial[MAX_PATH];
            if (varied && SUCCEEDED(StringCchPrintfW(partial, ARRAYSIZE(partial), L"%s.part", path))) {
                HANDLE file = CreateFileW(partial, GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
                if (file != INVALID_HANDLE_VALUE) {
                    BITMAPFILEHEADER bmp = {0x4d42, sizeof(bmp) + sizeof(header) + bytes, 0, 0, sizeof(bmp) + sizeof(header)};
                    ok = emit(file, &bmp, sizeof(bmp)) && emit(file, &header, sizeof(header)) && emit(file, pixels, bytes) && FlushFileBuffers(file);
                    CloseHandle(file);
                    ok = ok && MoveFileExW(partial, path, MOVEFILE_WRITE_THROUGH);
                    if (!ok) DeleteFileW(partial);
                }
            }
        }
        if (previous) SelectObject(copy, previous);
    }
    if (bitmap) DeleteObject(bitmap);
    if (copy) DeleteDC(copy);
    if (src) ReleaseDC(window, src);
    return ok;
}

// Read the active document through the vendor's Python bindings. All Python
// object ownership and VC10 containers stay within the vendor runtime.
const char geometry_procedure[] = R"PY(
import mine
from mine_enum import EntityType

entities = mine.ViewportEntityIter(mine.GetActiveDbDatabase(), EntityType.kSolidsObject)
if not 0 < entities.size() <= 64:
    raise ValueError('expected active solid entities')
solids = []
for index in xrange(entities.size()):
    face = mine.pyDbFace(entities.at(index))
    if not face.isClosed():
        raise ValueError('active solid has an open surface')
    points, indices = mine.ListPoint3d(), mine.ListInt()
    face.showVertexData(points)
    face.showFaceList(indices)
    count = face.getTriCount()
    if not (3 <= points.size() <= 20000 and 1 <= count <= 12000 and indices.size() == 4 * count):
        raise ValueError('unsupported native solid topology')
    triangles = []
    for offset in xrange(0, indices.size(), 4):
        if indices.at(offset) != 3:
            raise ValueError('expected native triangle list')
        triangles.append([indices.at(offset + j) for j in (1, 2, 3)])
    vertices = [[point.x, point.y, point.z] for point in (points.at(i) for i in xrange(points.size()))]
    solids.append({'native_volume_m3': abs(face.getGtsVolume()), 'vertices': vertices, 'faces': triangles})
report = {'schema': 'dmine-solid-geometry/v1', 'solids': solids}
)PY";

const char topic_geometry_procedure[] = R"PY(
import mine
from mine_enum import EntityType

db = mine.GetActiveDbDatabase()
counts = {}
surfaces = []
polylines = []
budget = 5000000
seen = set()
for kind in (EntityType.kSolidsObject, EntityType.kStringsObject, EntityType.kUnkownObject):
    entities = mine.ViewportEntityIter(db, kind)
    if entities.size() > 4096:
        raise ValueError('topic entity count exceeds audit limit')
    for index in xrange(entities.size()):
        obj = entities.at(index)
        object_id = obj.GetObjectID()
        if object_id in seen:
            continue
        seen.add(object_id)
        entity_type = obj.GetType()
        name = obj.GetName().decode('mbcs', 'replace')
        if not name.startswith('AcDb'):
            name = str(entity_type)
        counts[name] = counts.get(name, 0) + 1
        if entity_type == 4 and kind == EntityType.kSolidsObject:
            face = mine.pyDbFace(obj)
            points, indices = mine.ListPoint3d(), mine.ListInt()
            face.showVertexData(points)
            face.showFaceList(indices)
            count = face.getTriCount()
            budget -= points.size() + 4 * count
            if budget < 0 or indices.size() != 4 * count:
                raise ValueError('topic mesh exceeds audit limit or is not triangulated')
            triangles = []
            for offset in xrange(0, indices.size(), 4):
                if indices.at(offset) != 3:
                    raise ValueError('expected native triangle list')
                triangles.append([indices.at(offset + j) for j in (1, 2, 3)])
            vertices = [[p.x, p.y, p.z] for p in (points.at(i) for i in xrange(points.size()))]
            closed = face.isClosed()
            surfaces.append({'closed': closed, 'volume_m3': abs(face.getGtsVolume()) if closed else None,
                             'layer': face.getLayerName().decode('mbcs', 'replace'),
                             'sublayer': face.getSubLayerName().decode('mbcs', 'replace'),
                             'vertices': vertices, 'faces': triangles})
        elif entity_type == 1 and kind == EntityType.kStringsObject:
            line = mine.pyDb3DPolyline(obj)
            budget -= line.getCount()
            if budget < 0:
                raise ValueError('topic polylines exceed audit limit')
            points = [[p.x, p.y, p.z] for p in (line.getAt(i) for i in xrange(line.getCount()))]
            polylines.append({'closed': line.isClosed(), 'length_m': line.get3DLength(), 'vertices': points})
report = {'schema': 'dmine-topic-geometry/v1', 'entities': counts, 'surfaces': surfaces, 'polylines': polylines}
)PY";

const char block_report_procedure[] = R"PY(
import mine
from mine_enum import Block_Select_Sample_Type

stem = output_path[:-5]
model = mine.GetActiveDbDatabase().getBlockModel()
model_path = model.getBlockModelPath().decode('mbcs')
if not model.getConnect() or os.path.normcase(os.path.abspath(model_path)) != os.path.normcase(stem + u'.blk'):
    raise ValueError('expected the staged block model in the active drawing')
def totals(blocks):
    count = blocks.size()
    if not 0 < count <= 400000:
        raise ValueError('block list is empty or exceeds audit limit')
    report = mine.BlocksReport(model)
    if not report.runIt(blocks):
        raise ValueError('vendor could not summarize block model')
    sizes = {}
    for i in xrange(count):
        p = blocks.getBlockSize(i)
        size = (p.x, p.y, p.z)
        sizes[size] = sizes.get(size, 0) + 1
    return {'volume_m3': report.getTotalVolume(), 'block_count': count,
            'size_counts': [list(size) + [quantity] for size, quantity in sorted(sizes.items())]}
blocks = mine.ListBlocks(model, True)
full = totals(blocks)
selected = mine.ListBlocks(model, False)
constraint_ok = selected.addSolidsConstraintByFile((stem + u'.3dm').encode('mbcs'), True,
                                                    Block_Select_Sample_Type.kSelectSampleInsideSolid)
inside = totals(selected) if constraint_ok and selected.size() else None
report = {'schema': 'dmine-block-report/v1', 'full_model': full, 'inside_solid': inside,
          'constraint_accepted': bool(constraint_ok)}
)PY";

const char reserve_cells_procedure[] = R"PY(
import mine

db = mine.GetActiveDbDatabase()
model = db.getBlockModel()
if not model.getConnect():
    raise ValueError('no active block model')
cells = mine.ListBlocks(model, True)
if not 0 < cells.size() <= 400000:
    raise ValueError('block count invalid')
rows = []
for i in xrange(cells.size()):
    size, center = cells.getBlockSize(i), cells.getBlockCenter(i)
    rows.append([center.x, center.y, center.z, size.x, size.y, size.z,
                 cells.getBlockValueAt(i, 'TFe'), cells.getBlockValueAt(i, u'\u6bd4\u91cd'.encode('mbcs')),
                 cells.getBlockStringAt(i, u'\u7c7b\u578b'.encode('mbcs'), 0).decode('mbcs', 'replace')])
report = {'schema': 'dmine-reserve-cells/v1', 'rows': rows}
)PY";

const char save_strings_procedure[] = R"PY(
import mine
from mine_enum import EntityType

db = mine.GetActiveDbDatabase()
iterators = [mine.ViewportEntityIter(db, kind) for kind in (EntityType.kStringsObject, EntityType.kUnkownObject)]
selected = {}
for entities in iterators:
    if entities.size() > 4096:
        raise ValueError('topic entity count exceeds audit limit')
    for i in xrange(entities.size()):
        obj = entities.at(i)
        if obj.GetType() in (13, 31):
            selected[obj.GetObjectID()] = obj
types = set(obj.GetType() for obj in selected.values())
if types not in ({13}, {31}):
    raise ValueError('unsupported entity types for topic export')
target = output_path[:-5] + u'.3ds'
if os.path.lexists(target):
    raise ValueError('topic output already exists')
objects = mine.ListDb()
for object_id in sorted(selected):
    objects.push_back(selected[object_id])
saved = mine.pyFileSave(target.encode('mbcs')).writeFile(db, objects)
report = {'schema': 'dmine-topic-strings/v1', 'entity_count': objects.size(),
          'entity_type': min(types), 'saved': bool(saved) and os.path.isfile(target)}
)PY";

const char active_procedure[] = R"PY(
import mine
from mine_enum import EntityType

db = mine.GetActiveDbDatabase()
records = {}
objects = mine.ListDb()
for kind in sorted(set(value for key, value in vars(EntityType).items()
                       if key.startswith('k') and isinstance(value, (int, long)))):
    entities = mine.ViewportEntityIter(db, kind)
    if entities.size() > 100000:
        raise ValueError('active drawing exceeds entity limit')
    for i in xrange(entities.size()):
        obj = entities.at(i)
        identity = obj.GetObjectID()
        if identity in records:
            continue
        records[identity] = obj
        objects.push_back(obj)

suffix = os.path.splitext(output_path)[1].lower()
if suffix == '.json':
    model = db.getBlockModel()
    connected = model.getConnect()
    drillholes = db.getDrillHoleManage()
    paper = db.getPaperLayoutManager()
    fields = [{'name': model.getAttriNameAt(i).decode('mbcs'), 'type': model.getAttriTypeAt(i)}
              for i in xrange(model.getAttriCount())] if connected else []
    report = {'schema': 'dmine-active-entities/v1', 'entities': [
        {'id': str(identity), 'type': int(obj.GetType()), 'class': obj.GetName().decode('mbcs', 'replace')}
        for identity, obj in sorted(records.items())],
        'block_model': {'connected': bool(connected), 'fields': fields},
        'drillhole_databases': drillholes.getCount() if drillholes is not None else 0,
        'paper_layouts': paper.getLayoutCount() if paper is not None else 0}
else:
    target = output_path
    output_path += u'.json'
    if os.path.lexists(target) or os.path.lexists(output_path):
        raise ValueError('active drawing output already exists')
    if suffix == '.blk':
        model = db.getBlockModel()
        saved = model.getConnect() and model.write3DMineBlkFile(target.encode('mbcs'))
    elif suffix == '.dxf':
        saved = mine.pyFileSaveCad(target.encode('mbcs')).writeFile(db, objects)
    else:
        saved = mine.pyFileSave(target.encode('mbcs')).writeFile(db, objects)
    if not saved or not os.path.isfile(target) or not os.path.getsize(target):
        raise ValueError('vendor did not write the drawing')
    report = {'schema': 'dmine-active-export/v1', 'entities': objects.size(), 'bytes': os.path.getsize(target)}
)PY";

const char report_footer[] = R"PY(
data = json.dumps(report, allow_nan=False)
partial = output_path + u'.part'
fd = os.open(partial, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_BINARY)
try:
    with os.fdopen(fd, 'wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    os.rename(partial, output_path)
finally:
    if os.path.isfile(partial):
        os.remove(partial)
)PY";

Status export_report(const wchar_t* path, const char* procedure) {
    HMODULE py = GetModuleHandleW(L"python27.dll");
    if (!py || !GetModuleHandleW(L"Module_40_Python.dll")) return Unsupported;
    auto initialized_py = lookup<int (*)()>(py, "Py_IsInitialized");
    auto ensure = lookup<int (*)()>(py, "PyGILState_Ensure");
    auto release_gil = lookup<void (*)(int)>(py, "PyGILState_Release");
    auto new_dict = lookup<void* (*)()>(py, "PyDict_New");
    auto builtins = lookup<void* (*)()>(py, "PyEval_GetBuiltins");
    auto put = lookup<int (*)(void*, const char*, void*)>(py, "PyDict_SetItemString");
    auto unicode = lookup<void* (*)(const wchar_t*, ptrdiff_t)>(py, "PyUnicodeUCS2_FromWideChar");
    auto run = lookup<void* (*)(const char*, int, void*, void*, void*)>(py, "PyRun_StringFlags");
    auto decref = lookup<void (*)(void*)>(py, "Py_DecRef");
    auto clear_error = lookup<void (*)()>(py, "PyErr_Clear");
    if (!initialized_py || !initialized_py() || !ensure || !release_gil || !new_dict || !builtins ||
        !put || !unicode || !run || !decref || !clear_error) return Unsupported;
    int gil = ensure();
    void* scope = new_dict();
    void* filename = unicode(path, static_cast<ptrdiff_t>(wcslen(path)));
    void* result = nullptr;
    std::string source = std::string("import json\nimport os\n") + procedure + report_footer;
    if (scope && filename && put(scope, "__builtins__", builtins()) == 0 && put(scope, "output_path", filename) == 0)
        result = run(source.c_str(), 257, scope, scope, nullptr);  // Py_file_input
    const bool ok = result != nullptr;
    if (result) decref(result);
    if (filename) decref(filename);
    if (scope) decref(scope);
    if (!ok) clear_error();
    release_gil(gil);
    return ok ? Ok : Failed;
}

const char* topic_command(const char* name) {
    if (strnlen_s(name, 64) == 64) return nullptr;
    if (strcmp(name, "pit") == 0) return "AppServerM14::PitOptimise";
    if (strcmp(name, "schedule") == 0) return "AppServerM16::SchedularSetup";
    if (strcmp(name, "vent") == 0) return "AppServerM9::VentSimulate";
    if (strcmp(name, "block") == 0) return "AppServerM6::BlockReportSortBySolid";
    return nullptr;
}

const CommandEntry* lookup_command(const char* key) {
    if (strnlen_s(key, 64) == 64) return nullptr;
    for (const auto& entry : command_entries)
        if (strcmp(key, entry.key) == 0) return &entry;
    return nullptr;
}

bool physical_file(const wchar_t* path) {
    auto attributes = GetFileAttributesW(path);
    return attributes != INVALID_FILE_ATTRIBUTES && !(attributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT));
}

Status execute(Job* job, uint32_t& flags) {
    const Request& request = job->input;
    if (request.action == CloseTestModal) {
        if (!test_modal || request.revision != revision) return Stale;
        return PostMessageW(test_modal, WM_CLOSE, 0, 0) ? Ok : Failed;
    }
    if (modal_count || modal_overflow) return Modal;
    if (request.revision != revision) return Stale;
    if (active_job) return Busy;
    if (request.action == Probe) {
        if (get_database()) flags |= 4u;
        if (get_view()) flags |= 8u;
        if (GetModuleHandleW(L"Module_40_Python.dll")) flags |= 16u;
        HMODULE python = GetModuleHandleW(L"python27.dll");
        auto initialized_py = python ? lookup<int (*)()>(python, "Py_IsInitialized") : nullptr;
        if (initialized_py && initialized_py()) flags |= 32u;
        if (GetModuleHandleW(L"mine.pyd")) flags |= 64u;
        return Ok;
    }

    wchar_t path[MAX_PATH];
    const char* vendor_text = "AppServerM0::ZoomBack";
    char ansi[MAX_PATH];
    if (request.action == TopicCommand) {
        vendor_text = topic_command(request.argument);
        if (!vendor_text) return Invalid;
    }
    if (request.action == RunCommand) {
        const auto* entry = lookup_command(request.argument);
        if (!entry) return Invalid;
        if (entry->restricted) return PolicyRestricted;
        vendor_text = entry->command;
    }
    if (request.action == RunDraftCommand) {
        // The sign-off draft gate only admits the policy-restricted blasting
        // CAD set. Non-blasting commands keep their regular RunCommand path,
        // and every restricted entry still refuses the default action.
        const auto* entry = lookup_command(request.argument);
        if (!entry) return Invalid;
        if (!entry->restricted) return PolicyRestricted;
        vendor_text = entry->command;
    }
    if (request.action == Open || request.action == Capture || request.action == SolidGeometry ||
        request.action == TopicGeometry || request.action == BlockReport || request.action == SaveTopicStrings ||
        request.action == Inventory || request.action == SaveActive || request.action == DirectReserves ||
        request.action == ReserveCells) {
        if (!work_file(request.argument, path)) return Invalid;
        auto extension = wcsrchr(path, L'.');
        if (!extension) return Invalid;
        if (request.action == Capture) {
            if (_wcsicmp(extension, L".bmp") != 0) return Invalid;
        } else if (request.action == SaveActive) {
            if (_wcsicmp(extension, L".3dm") != 0 && _wcsicmp(extension, L".3ds") != 0 &&
                _wcsicmp(extension, L".dxf") != 0 && _wcsicmp(extension, L".blk") != 0) return Invalid;
            if (GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES) return Invalid;
        } else if (request.action != Open) {
            if (_wcsicmp(extension, L".json") != 0) return Invalid;
            if (request.action == BlockReport) {
                std::wstring stem(path, extension);
                if (!physical_file((stem + L".blk").c_str()) || !physical_file((stem + L".3dm").c_str())) return Invalid;
            }
        } else {
            if (_wcsicmp(extension, L".3dm") != 0 && _wcsicmp(extension, L".3ds") != 0 &&
                _wcsicmp(extension, L".dxf") != 0 && _wcsicmp(extension, L".blk") != 0) return Invalid;
            if (!physical_file(path)) return Invalid;
            BOOL lossy = FALSE;
            if (!WideCharToMultiByte(CP_ACP, WC_NO_BEST_FIT_CHARS, path, -1, ansi, ARRAYSIZE(ansi), nullptr, &lossy) || lossy) return Invalid;
            vendor_text = ansi;
        }
    }
    if (request.action != Open && request.action != Capture && request.action != ZoomBack &&
        request.action != ShortZoom && request.action != TestModal && request.action != FitWorld &&
        request.action != SolidGeometry && request.action != TopicCommand &&
        request.action != TopicGeometry && request.action != BlockReport && request.action != SaveTopicStrings &&
        request.action != RunCommand && request.action != RunDraftCommand &&
        request.action != Inventory && request.action != SaveActive &&
        request.action != DirectReserves && request.action != ReserveCells) return Unsupported;
    AcquireSRWLockExclusive(&state);
    ++revision;
    ReleaseSRWLockExclusive(&state);
    active_job = job;
    if (request.action == RunDraftCommand) {
        // The draft bit rides every snapshot taken during the vendor dispatch,
        // including modal completions raised by the CBT hook, so the Python
        // receipt layer can verify the native side acknowledged draft mode.
        AcquireSRWLockExclusive(&state);
        draft_dispatch = true;
        ReleaseSRWLockExclusive(&state);
    }
    Status status = Ok;
    if (request.action == TestModal) {
        MessageBoxW(frame, L"Private-desktop bridge verification", L"DMine bridge modal test", MB_OK);
    } else if (request.action == FitWorld) {
        auto* view = get_view();
        if (view && fit_world && force_update) {
            fit_world(view, nullptr);
            force_update(view);
        } else {
            status = Unsupported;
        }
    } else if (request.action == Capture) {
        if (!capture(path)) status = Failed;
    } else if (request.action == SolidGeometry) {
        status = export_report(path, geometry_procedure);
    } else if (request.action == TopicGeometry) {
        status = export_report(path, topic_geometry_procedure);
    } else if (request.action == BlockReport) {
        status = export_report(path, block_report_procedure);
    } else if (request.action == SaveTopicStrings) {
        status = export_report(path, save_strings_procedure);
    } else if (request.action == SaveActive || request.action == Inventory) {
        status = export_report(path, active_procedure);
    } else if (request.action == DirectReserves) {
        status = direct_reserves(path, flags) ? Ok : Failed;
    } else if (request.action == ReserveCells) {
        status = export_report(path, reserve_cells_procedure);
    } else {
        // CString's sole instance field is its VC10-owned character pointer.
        // By-value RunCommand owns destruction. OpenFile borrows the string.
        alignas(16) void* legacy = nullptr;
        make_string(&legacy);
        format_string(&legacy, "%s", request.action == ShortZoom ? "ZoomBack" : vendor_text);
        if (request.action == Open) {
            open_file(&legacy, get_database());
            destroy_string(&legacy);
        } else if (request.action == ZoomBack || request.action == TopicCommand ||
                   request.action == RunCommand || request.action == RunDraftCommand) {
            command(&legacy);
        } else {
            short_command(&legacy);
        }
    }
    if (request.action == RunDraftCommand) {
        AcquireSRWLockExclusive(&state);
        draft_dispatch = false;
        ReleaseSRWLockExclusive(&state);
    }
    active_job = nullptr;
    return status;
}

void refresh_title(HWND hwnd) {
    wchar_t title[ARRAYSIZE(frame_title)] = {};
    GetWindowTextW(hwnd, title, ARRAYSIZE(title));
    AcquireSRWLockExclusive(&state);
    if (wcscmp(frame_title, title) != 0) {
        StringCchCopyW(frame_title, ARRAYSIZE(frame_title), title);
        ++revision;
    }
    ReleaseSRWLockExclusive(&state);
}

LRESULT CALLBACK dispatch(HWND hwnd, UINT message, WPARAM wparam, LPARAM lparam, UINT_PTR, DWORD_PTR) {
    if (message == WM_SETTEXT) {
        auto result = DefSubclassProc(hwnd, message, wparam, lparam);
        refresh_title(hwnd);
        return result;
    }
    if (message != execute_message) return DefSubclassProc(hwnd, message, wparam, lparam);
    // The job pointer is taken from process-private storage, never from a window message.
    AcquireSRWLockExclusive(&state);
    Job* job = queued;
    queued = nullptr;
    if (job) InterlockedExchange(&job->started, 1);
    ReleaseSRWLockExclusive(&state);
    if (job) {
        uint32_t flags = 0;
        refresh_title(hwnd);
        auto result = execute(job, flags);
        refresh_title(hwnd);
        complete(job, result, flags);
        release(job);
    }
    return 0;
}

LRESULT CALLBACK attach_on_ui(int code, WPARAM wparam, LPARAM lparam) {
    auto* msg = reinterpret_cast<MSG*>(lparam);
    if (code >= 0 && wparam == PM_REMOVE && msg->message == initialize_message) {
        HWND candidate = get_frame();
        if (candidate && GetWindowThreadProcessId(candidate, nullptr) == GetCurrentThreadId() &&
            SetWindowSubclass(candidate, dispatch, 99, 0)) {
            cbt = SetWindowsHookExW(WH_CBT, watch_modal, nullptr, load_thread);
            if (cbt) {
                wchar_t title[ARRAYSIZE(frame_title)] = {};
                GetWindowTextW(candidate, title, ARRAYSIZE(title));
                AcquireSRWLockExclusive(&state);
                frame = candidate;
                StringCchCopyW(frame_title, ARRAYSIZE(frame_title), title);
                ReleaseSRWLockExclusive(&state);
                SetEvent(initialized);
            }
        }
    }
    return CallNextHookEx(nullptr, code, wparam, lparam);
}

void handle_request(const Request& input, Reply& output) {
    if (input.signature != magic) return snapshot(output, Invalid);
    if (input.action == Inspect) return snapshot(output, Ok);
    auto* job = static_cast<Job*>(HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, sizeof(Job)));
    if (!job) return snapshot(output, Failed);
    job->input = input;
    job->references = 2;
    job->ready = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    if (!job->ready) {
        HeapFree(GetProcessHeap(), 0, job);
        return snapshot(output, Failed);
    }
    AcquireSRWLockExclusive(&state);
    queued = job;
    ReleaseSRWLockExclusive(&state);
    if (PostMessageW(frame, execute_message, 0, 0) && WaitForSingleObject(job->ready, 12000) == WAIT_OBJECT_0) {
        output = job->output;
    } else {
        AcquireSRWLockExclusive(&state);
        bool unstarted = queued == job;
        if (unstarted) queued = nullptr;
        ReleaseSRWLockExclusive(&state);
        if (unstarted) release(job);
        snapshot(output, unstarted ? Busy : Unknown);
    }
    release(job);
}

PSECURITY_DESCRIPTOR owner_only() {
    HANDLE token;
    if (!OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &token)) return nullptr;
    DWORD length = 0;
    GetTokenInformation(token, TokenUser, nullptr, 0, &length);
    auto* user = static_cast<TOKEN_USER*>(HeapAlloc(GetProcessHeap(), 0, length));
    PSECURITY_DESCRIPTOR descriptor = nullptr;
    LPWSTR sid = nullptr;
    if (user && GetTokenInformation(token, TokenUser, user, length, &length) && ConvertSidToStringSidW(user->User.Sid, &sid)) {
        wchar_t sddl[256];
        if (SUCCEEDED(StringCchPrintfW(sddl, ARRAYSIZE(sddl), L"D:P(A;;GRGW;;;%s)", sid)))
            ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, SDDL_REVISION_1, &descriptor, nullptr);
        LocalFree(sid);
    }
    if (user) HeapFree(GetProcessHeap(), 0, user);
    CloseHandle(token);
    return descriptor;
}

DWORD WINAPI serve(void*) {
    if (!bind_vendor()) return 1;
    if (!GetModuleFileNameW(nullptr, work_path, ARRAYSIZE(work_path))) return 2;
    for (int depth = 0; depth < 3; ++depth) {
        auto* last = wcsrchr(work_path, L'\\');
        if (!last) return 2;
        *last = 0;
    }
    if (FAILED(StringCchCatW(work_path, ARRAYSIZE(work_path), L"\\work"))) return 2;
    initialize_message = RegisterWindowMessageW(L"DmineAgent.Initialize.v2");
    execute_message = RegisterWindowMessageW(L"DmineAgent.Execute.v2");
    initialized = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    if (!initialized || !initialize_message || !execute_message) return 3;
    HHOOK bootstrap = SetWindowsHookExW(WH_GETMESSAGE, attach_on_ui, self, load_thread);
    if (!bootstrap) return 4;
    bool ready = false;
    for (unsigned attempt = 0; attempt < 80 && !ready; ++attempt) {
        PostThreadMessageW(load_thread, initialize_message, 0, 0);
        ready = WaitForSingleObject(initialized, 125) == WAIT_OBJECT_0;
    }
    UnhookWindowsHookEx(bootstrap);
    CloseHandle(initialized);
    if (!ready) return 5;
    PSECURITY_DESCRIPTOR descriptor = owner_only();
    if (!descriptor) return 6;
    wchar_t name[96];
    StringCchPrintfW(name, ARRAYSIZE(name), L"\\\\.\\pipe\\dmine_bridge_%lu", GetCurrentProcessId());
    SECURITY_ATTRIBUTES security = {sizeof(security), descriptor, FALSE};
    HANDLE pipe = CreateNamedPipeW(name, PIPE_ACCESS_DUPLEX | FILE_FLAG_FIRST_PIPE_INSTANCE,
        PIPE_TYPE_MESSAGE | PIPE_READMODE_MESSAGE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS, 1, sizeof(Reply), sizeof(Request), 0, &security);
    LocalFree(descriptor);
    if (pipe == INVALID_HANDLE_VALUE) return 7;
    while (true) {
        if (ConnectNamedPipe(pipe, nullptr) || GetLastError() == ERROR_PIPE_CONNECTED) {
            Request request = {};
            DWORD received = 0;
            if (ReadFile(pipe, &request, sizeof(request), &received, nullptr) && received == sizeof(request)) {
                Reply reply = {};
                handle_request(request, reply);
                if (emit(pipe, &reply, sizeof(reply))) FlushFileBuffers(pipe);
            }
        }
        DisconnectNamedPipe(pipe);
    }
}
}

BOOL WINAPI DllMain(HINSTANCE module, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(module);
        self = module;
        load_thread = GetCurrentThreadId();
        // No waits or vendor calls while the process loader lock is held.
        if (HANDLE thread = CreateThread(nullptr, 0, serve, nullptr, 0, nullptr)) CloseHandle(thread);
    }
    return TRUE;
}
