# -*- coding: utf-8 -*-
"""AIWidgetDock — компактный виджет лимитов ИИ (Claude, Codex, Antigravity, Grok).
Один блок: строка ИИ появляется, только пока его программа запущена.
Движок чтения лимитов — тот же, что у виджетов DesktopClaudeWidget (engine.py)."""
import sys, os, re, html, json, time, glob, csv, threading, subprocess, importlib.util, urllib.request, tempfile, shutil
from datetime import datetime

APP = 'AIWidgetDock'
VERSION = '1.3.11'
REPO = 'ivankoval921-bit/AIWidgetDock'
DATA = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), APP)
os.makedirs(os.path.join(DATA, 'engine'), exist_ok=True)
RES = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
CFG_FILE = os.path.join(DATA, 'settings.json')
STATS_FILE = os.path.join(DATA, 'stats.csv')
LOG_FILE = os.path.join(DATA, 'dock.log')

from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF, QObject, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QFont, QPixmap, QPen, QPainterPath, QFontMetrics, QIcon
from PyQt6.QtWidgets import (QApplication, QWidget, QMenu, QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
                             QLabel, QComboBox, QSlider, QCheckBox, QPushButton, QFormLayout, QMessageBox,
                             QTextBrowser, QSystemTrayIcon, QSpinBox, QInputDialog, QTabWidget, QFrame,
                             QButtonGroup, QSizePolicy)


def log(m):
    try:
        if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 2_000_000:
            os.remove(LOG_FILE)
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(datetime.now().strftime('%Y-%m-%d %H:%M:%S ') + m + '\n')
    except Exception:
        pass


DEFAULTS = {'font': 'Segoe UI', 'bold': False, 'italic': False, 'upper': False, 'size': 12, 'scale': 100,
            'icon': 18, 'bg': 'black', 'bg_alpha': 85, 'x': -1, 'y': -1, 'first_run': True,
            'show': {'claude': True, 'codex': True, 'antigravity': True, 'grok': True},
            'chat_line': True, 'sound': True, 'cache_notify': True, 'ctx_notify': True, 'hide_min': False,
            'chat_limit': {'claude': 400, 'codex': 400, 'antigravity': 500, 'grok': 400},
            'ttl': {'claude': 'auto', 'codex': 'auto'}, 'autostart_init': False, 'lnk_made': False, 'ui': {}, 'no_auto_update': False}
TTLS = [('Авто', 'auto'), ('5 минут', '300'), ('10 минут', '600'), ('1 час', '3600')]
FONTS = ['Segoe UI', 'Segoe UI Semibold', 'Arial', 'Verdana', 'Tahoma', 'Calibri', 'Consolas', 'Bahnschrift',
         'Trebuchet MS', 'Roboto', 'Cascadia Mono', 'Georgia']


# ---------- конструктор вида: готовые наборы, темы, элементы ----------
UI_DEFAULT = {'shape': 'stack', 'icon': True, 'dot': True, 'session': True, 'week': True, 'chat': True,
              'pct': True, 'time': True, 'date': True, 'cache': True, 'tokens': True,
              'bars': False, 'bar_pos': 'right', 'bar_w': 36, 'time_short': False, 'theme': 'black', 'preset': 'Стандарт', 'chat_pos': 'side'}
_NOTXT = {'chat': False, 'time': False, 'date': False, 'dot': False}
PRESETS = [   # (название, что меняется относительно «Стандарта»)
    ('Стандарт', {}),
    ('Стандарт: чат третьей строкой', {'chat_pos': 'row'}),
    ('Стандарт с линиями', {'bars': True}),
    ('Линии под цифрами', {'bars': True, 'bar_pos': 'below', 'chat': False, 'date': False}),
    ('Без строки чата', {'chat': False}),
    ('Проценты и время', {'chat': False, 'date': False}),
    ('Только проценты', {'chat': False, 'time': False, 'date': False}),
    ('Только 5 часов', {'week': False, 'chat': False, 'date': False}),
    ('Проценты и линии', {'chat': False, 'time': False, 'date': False, 'bars': True}),
    ('Значок и линии, без цифр', {'chat': False, 'dot': False, 'bars': True, 'bar_pos': 'only', 'bar_w': 70}),
    ('Узкий столбик: проценты', dict(_NOTXT, week=False)),
    ('Полоса: проценты', dict(_NOTXT, shape='strip', week=False)),
    ('Полоса: 5 часов и неделя', dict(_NOTXT, shape='strip')),
    ('Полоса: проценты и линии', dict(_NOTXT, shape='strip', week=False, bars=True, bar_pos='below')),
    ('Полоса: значки и линии', {'shape': 'strip', 'chat': False, 'dot': False, 'bars': True, 'bar_pos': 'only', 'bar_w': 34}),
    ('Квадрат: проценты', dict(_NOTXT, shape='grid', week=False)),
    ('Квадрат: проценты и линии', dict(_NOTXT, shape='grid', week=False, bars=True, bar_pos='below')),
    ('Квадрат: полные строки', {'shape': 'grid', 'chat': False, 'date': False}),
]
THEMES = {
    'black': {'label': 'Чёрная', 'bg': (13, 15, 18), 'border': (42, 45, 51), 'sep': (232, 232, 232, 190), 'track': (255, 255, 255, 45), 'grey': '#9aa0a6', 'darken': False},
    'green': {'label': 'Зелёная', 'bg': (9, 30, 20), 'border': (34, 98, 62), 'sep': (140, 210, 165, 170), 'track': (255, 255, 255, 45), 'grey': '#9fb8a8', 'darken': False},
    'gray': {'label': 'Серая', 'bg': (54, 57, 64), 'border': (92, 96, 105), 'sep': (215, 217, 222, 160), 'track': (255, 255, 255, 50), 'grey': '#b4b8bf', 'darken': False},
    'blue': {'label': 'Синяя', 'bg': (12, 21, 42), 'border': (40, 66, 118), 'sep': (160, 188, 235, 160), 'track': (255, 255, 255, 45), 'grey': '#9db0d0', 'darken': False},
    'light': {'label': 'Светлая', 'bg': (246, 247, 249), 'border': (196, 200, 207), 'sep': (60, 64, 70, 110), 'track': (0, 0, 0, 40), 'grey': '#5f6368', 'darken': True},
}
ELEMENTS = [('icon', 'Значок ИИ'), ('dot', 'Цветная точка у цифр'), ('session', 'Строка 5 часов'), ('week', 'Строка недели'),
            ('chat', 'Строка чата'), ('pct', 'Проценты'), ('time', 'Время до сброса 5 часов'), ('date', 'Дата сброса недели'),
            ('cache', 'Кэш (таймер)'), ('tokens', 'Токены чата'), ('bars', 'Тонкие линии-индикаторы'),
            ('time_short', 'Короткое время (4ч вместо 4:31)')]


def fmt_short(ts):
    s = ts - time.time()
    if s <= 0:
        return '0м'
    if s >= 48 * 3600:
        return '%dд' % (s // 86400)
    if s >= 3600:
        return '%dч' % (s // 3600)
    return '%dм' % max(1, int(s // 60))


def load_cfg():
    c = json.loads(json.dumps(DEFAULTS))
    try:
        with open(CFG_FILE, encoding='utf-8') as f:
            c.update(json.load(f))
    except Exception:
        pass
    return c


def save_cfg(c):
    try:
        with open(CFG_FILE, 'w', encoding='utf-8') as f:
            json.dump(c, f, ensure_ascii=False, indent=1)
    except Exception as e:
        log('save cfg: %s' % e)


# ---------- шкала: 5 зон по 20% (израсходовано) ----------
ZONES = ['#2fb35a', '#e0b400', '#f07a16', '#e8203c']


def zone_color(pct):
    try:
        p = float(pct)
    except Exception:
        return QColor('#9aa0a6')
    return QColor(ZONES[0 if p < 25 else 1 if p < 55 else 2 if p < 90 else 3])   # 0–25 зелёная, 25–55 жёлтая, 55–90 оранжевая, 90+ красная


# ---------- плавные цвета столбиков в окне подробностей: (процент, цвет) ----------
LIM_STOPS = [(0, '#2fb35a'), (18, '#2fb35a'), (32, '#e0b400'), (50, '#e0b400'), (62, '#f07a16'), (82, '#f07a16'), (92, '#e8203c')]
TOK_STOPS = [(0, '#2fb35a'), (30, '#2fb35a'), (40, '#e0b400'), (62, '#e0b400'), (75, '#f07a16'), (82, '#f07a16'), (90, '#e8203c')]
CACHE_STOPS = [(0, '#2fb35a'), (35, '#2fb35a'), (50, '#e0b400'), (65, '#e0b400'), (75, '#f07a16'), (83, '#f07a16'), (90, '#e8203c')]   # по доле ушедшего времени


def smooth_color(pct, stops):
    try:
        p = float(pct)
    except Exception:
        return QColor('#9aa0a6')
    if p <= stops[0][0]:
        return QColor(stops[0][1])
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if p <= p1:
            t = (p - p0) / float(p1 - p0); a = QColor(c0); b = QColor(c1)
            return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t), int(a.blue() + (b.blue() - a.blue()) * t))
    return QColor(stops[-1][1])


# ---------- чат: 4 зоны по заполнению окна (доли предела: 150/300/350 из 400) ----------
TOK_ZONES = ['#2fb35a', '#e0b400', '#f07a16', '#e8203c']


def fmt_k(n):
    return '%dk' % round(n / 1000.0)


def proc_running(names, out=None):
    try:
        if out is None:
            out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'], creationflags=0x08000000).decode('utf-8', 'ignore').lower()
        return any(('"%s"' % n) in out for n in names)
    except Exception:
        return False


def window_running(names, out):
    """Программа запущена И у неё есть видимое окно. После закрытия окна Antigravity остаются фоновые
    процессы без окон: по одному факту процесса виджет считал бы его запущенным."""
    import ctypes
    from ctypes import wintypes
    try:
        pids = set()
        for ln in out.splitlines():
            p = ln.split('","')
            if len(p) >= 2 and p[0].strip('"') in names:
                pids.add(int(p[1].strip('"')))
        if not pids:
            return False
        u = ctypes.windll.user32
        found = [False]
        WNDENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(hwnd, _):
            if u.IsWindowVisible(hwnd):
                pid = wintypes.DWORD(); u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value in pids:
                    if u.IsIconic(hwnd):   # свёрнутое окно — программа всё ещё открыта
                        found[0] = True; return False
                    r = wintypes.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
                    if r.right - r.left > 100 and r.bottom - r.top > 60 and r.left > -30000:
                        found[0] = True; return False
            return True
        u.EnumWindows(WNDENUM(cb), 0)
        return found[0]
    except Exception:
        return True   # при сбое проверки не прячем строку


def window_state(names, out):
    """Состояние окон программы ИИ: 'open' — есть развёрнутое окно на экране, 'min' — только свёрнутые окна,
    'tray' — процесс работает без окон (сидит в трее), None — программа не запущена."""
    import ctypes
    from ctypes import wintypes
    try:
        pids = set()
        for ln in out.splitlines():
            p = ln.split('","')
            if len(p) >= 2 and p[0].strip('"') in names:
                pids.add(int(p[1].strip('"')))
        if not pids:
            return None
        u = ctypes.windll.user32
        res = {'open': False, 'min': False}
        WNDENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(hwnd, _):
            try:
                if u.IsWindowVisible(hwnd) and not u.GetWindow(hwnd, 4):   # видимое окно верхнего уровня без владельца
                    pid = wintypes.DWORD(); u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    if pid.value in pids:
                        if u.IsIconic(hwnd):
                            res['min'] = True
                        else:
                            r = wintypes.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
                            if r.right - r.left > 200 and r.bottom - r.top > 150 and r.left > -30000:
                                res['open'] = True; return False
            except Exception:
                pass
            return True
        u.EnumWindows(WNDENUM(cb), 0)
        return 'open' if res['open'] else 'min' if res['min'] else 'tray'
    except Exception:
        return 'open'   # при сбое проверки строку не прячем


def desktop_dir():
    """Папка рабочего стола пользователя (может быть перенесена, например, на D:)."""
    try:
        import ctypes
        from ctypes import wintypes
        buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf)
        if buf.value and os.path.isdir(buf.value):
            return buf.value
    except Exception:
        pass
    return os.path.join(os.path.expanduser('~'), 'Desktop')


def make_shortcut(lnk, target):
    """Создать или поправить ярлык (только если он ведёт не туда)."""
    try:
        q = lambda s: s.replace("'", "''")
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');if($s.TargetPath -ne '%s'){$s.TargetPath='%s';"
              "$s.WorkingDirectory='%s';$s.IconLocation='%s,0';$s.Description='AIWidgetDock — лимиты ИИ';$s.Save()}"
              % (q(lnk), q(target), q(target), q(os.path.dirname(target)), q(target)))
        subprocess.run(['powershell', '-NoProfile', '-Command', ps], creationflags=0x08000000, timeout=30)
    except Exception as ex:
        log('shortcut %s: %r' % (lnk, ex))


INSTALL_DIR = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'Programs', 'AIWidgetDock_Widget')   # своя папка: в Programs\AIWidgetDock стоит старый установщик 1.0.0
INSTALL_EXE = os.path.join(INSTALL_DIR, APP + '.exe')


def update_bat_text(new, exe, flag, target, name, prev, failed, heartbeat):
    """Текст bat для безопасной замены exe: если новая версия не запустилась, возвращается прежняя."""
    if heartbeat:   # версии с 1.3.0 сами отмечают успешный запуск файлом started.flag
        check = 'if exist "%s" goto ok' % flag
    else:           # старые версии: достаточно, что процесс жив через 12 секунд
        check = 'if %%k%% GEQ 12 (tasklist /FI "IMAGENAME eq %s" 2>nul | find /i "%s" >nul && goto ok)' % (name, name)
    t = r"""@echo off
chcp 65001 >nul
set n=0
:r
set /a n+=1
ping 127.0.0.1 -n 4 >nul
copy /y "@NEW@" "@EXE@" >nul 2>&1
if errorlevel 1 if %n% LSS 20 goto r
if errorlevel 1 goto fail
del "@FLAG@" >nul 2>&1
start "" "@EXE@"
set k=0
:w
set /a k+=1
ping 127.0.0.1 -n 2 >nul
@CHECK@
if %k% LSS 30 goto w
goto fail
:ok
del "@TARGET@" >nul 2>&1
exit /b 0
:fail
taskkill /F /IM "@NAME@" >nul 2>&1
ping 127.0.0.1 -n 3 >nul
set m=0
:b
set /a m+=1
copy /y "@PREV@" "@EXE@" >nul 2>&1
if errorlevel 1 if %m% LSS 10 (ping 127.0.0.1 -n 3 >nul & goto b)
move /y "@TARGET@" "@FAILED@" >nul 2>&1
start "" "@EXE@"
"""
    for k_, v_ in (('@NEW@', new), ('@EXE@', exe), ('@FLAG@', flag), ('@CHECK@', check), ('@TARGET@', target), ('@NAME@', name), ('@PREV@', prev), ('@FAILED@', failed)):
        t = t.replace(k_, v_)
    return t.replace('\n', '\r\n')


def listen_pids(ports):
    """PID процессов, слушающих указанные порты (браузеры виджета с remote-debugging)."""
    import ctypes
    from ctypes import wintypes
    res = set()
    f = ctypes.windll.iphlpapi.GetExtendedTcpTable
    size = wintypes.DWORD(0)
    f(None, ctypes.byref(size), False, 2, 3, 0)
    buf = ctypes.create_string_buffer(size.value + 64)
    size = wintypes.DWORD(size.value + 64)
    if f(buf, ctypes.byref(size), False, 2, 3, 0) != 0:
        return res
    n = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ulong))[0]
    arr = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ulong))
    for i in range(n):
        base = 1 + 6 * i
        v = arr[base + 2]
        if (((v & 0xFF) << 8) | ((v >> 8) & 0xFF)) in ports:
            res.add(arr[base + 5])
    # 1.3.11: браузер мог сесть на [::1] (IPv6)
    size = wintypes.DWORD(0)
    f(None, ctypes.byref(size), False, 23, 3, 0)
    buf = ctypes.create_string_buffer(size.value + 128)
    size = wintypes.DWORD(size.value + 128)
    if f(buf, ctypes.byref(size), False, 23, 3, 0) == 0:
        arr = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ulong))
        for i in range(arr[0]):
            base = 1 + 14 * i
            v = arr[base + 5]
            if (((v & 0xFF) << 8) | ((v >> 8) & 0xFF)) in ports:
                res.add(arr[base + 13])
    return res


def hide_port_windows(port):
    """Спрятать окна браузера виджета после входа (сам браузер работает дальше)."""
    import ctypes
    from ctypes import wintypes
    pids = listen_pids({int(port)}); u = ctypes.windll.user32
    if not pids:
        return
    WNDENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        pid = wintypes.DWORD(); u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and u.IsWindowVisible(hwnd):
            cls = ctypes.create_unicode_buffer(64); u.GetClassNameW(hwnd, cls, 64)
            if cls.value.startswith('Chrome_WidgetWin'):
                u.SetWindowPos(hwnd, 0, -32000, -32000, 0, 0, 0x0001 | 0x0004 | 0x0010)
                u.ShowWindow(hwnd, 0)
        return True
    u.EnumWindows(WNDENUM(cb), 0)


def hide_bridge_windows(ports):
    """Прячет окна служебных браузеров виджета (свёрнутые / за экраном), чтобы не висели на панели задач.
    Окно входа в аккаунт (видимое на экране) не трогаем."""
    import ctypes
    from ctypes import wintypes
    pids = listen_pids(ports)
    if not pids:
        return
    u = ctypes.windll.user32
    WNDENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        try:
            if u.IsWindowVisible(hwnd):
                pid = wintypes.DWORD(); u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value in pids:
                    cls = ctypes.create_unicode_buffer(64); u.GetClassNameW(hwnd, cls, 64)
                    if cls.value == 'Chrome_WidgetWin_1':
                        r = wintypes.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
                        if u.IsIconic(hwnd) or r.left <= -30000:
                            u.ShowWindow(hwnd, 0)
        except Exception:
            pass
        return True
    u.EnumWindows(WNDENUM(cb), 0)


def make_start_shortcut():
    """Ярлык в меню «Пуск» — запасной способ запустить виджет."""
    try:
        if not getattr(sys, 'frozen', False):
            return
        lnk = os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'AIWidgetDock.lnk')
        if os.path.exists(lnk):
            return
        ps = "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');$s.TargetPath='%s';$s.WorkingDirectory='%s';$s.Save()" % (
            lnk, sys.executable, os.path.dirname(sys.executable))
        subprocess.run(['powershell', '-NoProfile', '-Command', ps], creationflags=0x08000000, timeout=30)
    except Exception as ex:
        log('start shortcut: %r' % ex)


# ---------- данные ----------
class AIState:
    def __init__(self, key, title, icon):
        self.key, self.title, self.icon = key, title, icon
        self.running = False
        self.s_pct = None; self.s_reset = 0.0
        self.w_pct = None; self.w_reset = 0.0
        self.ctx_used = None; self.ctx_max = None; self.ctx_ts = 0.0
        self.approx = False
        self.updated = 0.0
        self.source = ''
        self.ch_used = None; self.ch_ts = 0.0; self.ch_ttl = 0; self.ch_src = ''   # текущий чат: токены, время последнего хода
        self.ch_approx = False   # токены оценены по длине текста (Claude Desktop), а не взяты из журнала
        self.al_ts = 0.0; self.al_beep = 0.0; self.al_zone = -1


class Bus(QObject):
    changed = pyqtSignal()
    procs = pyqtSignal(object)   # результат проверки программ ИИ из фонового потока
    show_req = pyqtSignal()      # повторный запуск exe просит показать виджет
    upd = pyqtSignal(object)     # обновление скачано в фоне и готово к установке


def iso_ts(s):
    try:
        return datetime.fromisoformat(str(s).replace('Z', '+00:00')).timestamp()
    except Exception:
        return 0.0


def stat(ai, note=''):
    """Скрытая статистика для проверки расчётов: %APPDATA%\\AIWidgetDock\\stats.csv"""
    try:
        new = not os.path.exists(STATS_FILE)
        with open(STATS_FILE, 'a', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            if new:
                w.writerow(['time', 'ai', 'running', 'session_pct', 'session_reset', 'week_pct', 'week_reset', 'ctx_used', 'ctx_max', 'source', 'note'])
            fmt = lambda t: datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M') if t else ''
            w.writerow([datetime.now().strftime('%Y-%m-%d %H:%M:%S'), ai.key, int(ai.running), ai.s_pct, fmt(ai.s_reset), ai.w_pct,
                        fmt(ai.w_reset), ai.ctx_used, ai.ctx_max, ai.source, note])
    except Exception:
        pass


def load_engine(target):
    path = os.path.join(RES, 'engine.py')
    if RES not in sys.path:
        sys.path.insert(0, RES)
    saved = sys.argv
    sys.argv = ['engine', '--target', target]
    try:
        spec = importlib.util.spec_from_file_location('engine_' + target, path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    finally:
        sys.argv = saved


class Engine:
    """Потоки чтения лимитов (движок виджетов) + локальное чтение журналов Codex."""
    def __init__(self, states, bus):
        self.st, self.bus = states, bus
        self.workers = {}
        self.mods = {}
        self.sessions = []

    def start(self, key):
        if key in self.workers or key == 'codex':
            return
        try:
            m = self.mods.get(key) or load_engine(key)
            self.mods[key] = m
            if key == 'claude':
                w = m.ClaudeSyncWorker()
                w.context_path = ''
                w.context_auto = True
                w.context_updated.connect(lambda d, k=key: self.on_ctx(k, d))
                w.sessions_updated.connect(lambda lst: setattr(self, 'sessions', list(lst)))   # аккаунты для меню «Выбрать аккаунт»
            elif key == 'grok':
                w = m.GrokSyncWorker()
            else:
                w = m.AntigravitySyncWorker()
            w.usage_fetched.connect(lambda d, k=key: self.on_usage(k, d))
            w.start()
            self.workers[key] = w
            self._beat = getattr(self, '_beat', {}); self._beat[key] = time.time()
            try:
                w.session_status.connect(lambda *a_, k=key: self._beat.__setitem__(k, time.time()))
            except Exception:
                pass
            log('engine started: ' + key)
        except Exception as e:
            log('engine %s: %r' % (key, e))

    def stop(self, key):
        w = self.workers.pop(key, None)
        if w:
            try:
                w.is_running = False
            except Exception:
                pass

    def refresh(self):
        for w in self.workers.values():
            try:
                w.force_refresh = True
            except Exception:
                pass
        self.read_all()

    def read_all(self):
        self.read_codex()
        self.read_claude_chat()
        self.read_claude_web()

    @staticmethod
    def _est_tokens(obj):
        """Грубая оценка токенов по тексту: кириллица ~2,2 символа на токен, остальное ~3,8."""
        cyr = oth = 0
        stack = [obj]
        while stack:
            x = stack.pop()
            if isinstance(x, str):
                for ch in x:
                    if '\u0400' <= ch <= '\u04ff':
                        cyr += 1
                    else:
                        oth += 1
            elif isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, dict):
                for k, v in x.items():
                    if k in ('text', 'thinking', 'input', 'content', 'partial_json') or isinstance(v, (list, dict)):
                        stack.append(v)
        return int(cyr / 2.2 + oth / 3.8)

    def read_claude_web(self):
        """Чаты Claude Desktop на ПК не пишутся. Берём последний чат с claude.ai через браузер виджета:
        время хода — точное (кэш живёт около часа после хода), токены — оценка по длине текста (знак ~)."""
        a = self.st['claude']
        now = time.time()
        if not a.running or now - getattr(self, '_web_ts', 0) < 60 or getattr(self, '_web_busy', False):
            return
        if a.ch_used and a.ch_ts and now - a.ch_ts < 900 and not a.ch_approx:
            return   # есть свежий точный журнал Claude Code
        self._web_ts = now; self._web_busy = True

        def run():
            try:
                m = self.mods.get('claude')
                if not m:
                    return
                best = None   # самый свежий чат среди всех аккаунтов, в которые вошли браузеры виджета
                for pr in m.load_cdp_profiles():
                    try:
                        orgs = m.cdp_fetch_json(pr['port'], '/api/organizations')
                        for o in orgs:
                            ou = o.get('uuid')
                            if not ou:
                                continue
                            lst = m.cdp_fetch_json(pr['port'], '/api/organizations/%s/chat_conversations?limit=5' % ou)
                            for c in lst:
                                ts = iso_ts(c.get('updated_at'))
                                if best is None or ts > best[0]:
                                    best = (ts, pr['port'], ou, c.get('uuid'))
                    except Exception as ex:
                        log('claude web %s: %r' % (pr.get('port'), ex))
                if not best or not best[3]:
                    return
                ts, port, ou, cu = best
                conv = m.cdp_fetch_json(port, '/api/organizations/%s/chat_conversations/%s?tree=True&rendering_mode=messages&render_all_tools=true' % (ou, cu), timeout=20)
                msgs = conv.get('chat_messages') or []
                last = max([iso_ts(x.get('created_at')) for x in msgs] + [ts]) if msgs else ts
                tok = self._est_tokens([x.get('content') or x.get('text') for x in msgs])
                if tok and last and (not a.ch_ts or last >= a.ch_ts):
                    a.ch_used, a.ch_ts, a.ch_src, a.ch_approx = tok, last, 'claude.ai ~', True
                    self.bus.changed.emit()
            except Exception as ex:
                log('claude web: %r' % ex)
            finally:
                self._web_busy = False
        threading.Thread(target=run, daemon=True).start()

    def read_claude_chat(self):
        # Текущий чат Claude Code: ~/.claude/projects/*/*.jsonl — токены и время последнего хода (кэш)
        a = self.st['claude']
        try:
            base = os.path.join(os.path.expanduser('~'), '.claude', 'projects')
            cands = []
            for d in os.scandir(base):
                if not d.is_dir():
                    continue
                for e in os.scandir(d.path):
                    if e.name.endswith('.jsonl'):
                        cands.append((e.stat().st_mtime, e.path))
            cands.sort(reverse=True)
            used = ts = ttl = None
            best = ''
            for _, best in cands[:40]:   # самый свежий файл с реальными ходами (пустые и служебные пропускаем)
                for span in (600000, 6000000):
                    with open(best, 'rb') as fh:
                        fh.seek(0, 2); n = fh.tell(); fh.seek(max(0, n - span))
                        lines = fh.read().decode('utf-8', 'ignore').splitlines()
                    used = ts = ttl = None
                    tries = 0
                    for ln in reversed(lines):
                        if '"usage"' not in ln:
                            continue
                        tries += 1
                        if tries > 400:
                            break
                        try:
                            d = json.loads(ln)
                        except ValueError:
                            continue
                        m = d.get('message')
                        u = m.get('usage') if isinstance(m, dict) else None
                        if not u or d.get('isSidechain') or m.get('model') == '<synthetic>':
                            continue
                        tot = sum(int(u.get(x) or 0) for x in ('input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens', 'output_tokens'))
                        if not tot:
                            continue
                        if used is None:
                            used, ts = tot, iso_ts(d.get('timestamp'))
                        cc = u.get('cache_creation') or {}
                        if int(cc.get('ephemeral_1h_input_tokens') or 0) > 0:
                            ttl = 3600
                        elif int(cc.get('ephemeral_5m_input_tokens') or 0) > 0:
                            ttl = 300
                        if ttl:
                            break
                    if used is not None:
                        break
                if used is not None:
                    break
            if used is None:
                return
            if not (a.ch_approx and a.ch_ts > (ts or 0)):   # оценку из браузера не затираем более старым журналом
                a.ch_used, a.ch_ts, a.ch_src, a.ch_approx = used, ts, os.path.basename(best), False
            if ttl:
                a.ch_ttl = ttl
        except Exception as e:
            log('claude chat: %r' % e)
        self.bus.changed.emit()

    def on_ctx(self, key, d):
        a = self.st[key]
        if not d or d.get('stale') or not d.get('tokens'):
            a.ctx_used = a.ctx_max = None; a.ctx_ts = 0.0
        else:
            a.ctx_ts = iso_ts(d.get('timestamp'))   # время последнего ответа = последний ход, от него идёт кэш
            a.ctx_used = int(d.get('tokens') or 0)
            a.ctx_max = int(d.get('limit') or 0) or None
        self.bus.changed.emit()

    def watchdog(self):
        """1.3.6: если поток данных молчит >90 с, умер, или ПК проснулся после сна - перезапуск потока."""
        now = time.time()
        last = getattr(self, '_wd_ts', now)
        self._wd_ts = now
        woke = now - last > 60   # таймер 15 с пропустил минуту+ = был сон/гибернация
        beat = getattr(self, '_beat', {})
        for key in list(self.workers):
            if key == 'claude':
                continue   # у Claude свой цикл без регулярных сигналов
            w = self.workers[key]
            dead = False
            try:
                dead = not w.isRunning()
            except Exception:
                pass
            silent = now - beat.get(key, now) > 90
            if woke or dead or silent:
                log('watchdog: restart %s (woke=%s dead=%s silent=%s)' % (key, woke, dead, silent))
                self.stop(key)
                self.start(key)

    def on_usage(self, key, d):
        self._beat = getattr(self, '_beat', {}); self._beat[key] = time.time()
        a = self.st[key]
        try:
            if key == 'claude':
                fh, sd = d.get('five_hour') or {}, d.get('seven_day') or {}
                if fh or sd:
                    a.s_pct = None if d.get('_five_unknown') else float(fh.get('utilization') or 0); a.s_reset = iso_ts(fh.get('resets_at'))
                    a.w_pct = float(sd.get('utilization') or 0); a.w_reset = iso_ts(sd.get('resets_at'))
                    a.source = 'claude api'
                    if d.get('_file'):
                        a.source = 'файл Claude Desktop ~' + datetime.fromtimestamp(d.get('_ts') or 0).strftime('%H:%M') + ' — войдите в этот аккаунт в браузере виджета'
                        a.approx = True
                    else:
                        a.approx = False
            elif key == 'antigravity':
                resp = d.get('response') or {}
                for g in resp.get('groups', []) or []:
                    for b in g.get('buckets', []) or []:
                        bid = b.get('bucketId', '')
                        used = 100.0 - float((b.get('remaining') or {}).get('value', 1.0)) * 100.0
                        rs = float((b.get('resetTime') or {}).get('seconds', 0) or 0)
                        if bid == 'gemini-5h':
                            a.s_pct, a.s_reset = used, rs
                        elif bid == 'gemini-weekly':
                            a.w_pct, a.w_reset = used, rs
                if d.get('chat_tokens'):
                    a.ctx_used = int(d.get('chat_tokens') or 0); a.ctx_max = 1000000
                a.source = 'antigravity'
            elif key == 'grok':
                budget = 50000000
                a.approx = True
                a.s_pct = min(100.0, 100.0 * float(d.get('session_tokens') or 0) / budget)
                a.w_pct = min(100.0, 100.0 * float(d.get('weekly_tokens') or 0) / budget)
                if d.get('context_tokens'):
                    a.ctx_used = int(d.get('context_tokens')); a.ctx_max = int(d.get('context_window') or 500000)
                a.source = 'grok sessions'
            a.updated = time.time()
            stat(a)
        except Exception as e:
            log('usage %s: %r' % (key, e))
        self.bus.changed.emit()

    def read_codex(self):
        """Codex сам пишет лимиты и заполнение окна в ~/.codex/sessions/*.jsonl"""
        a = self.st['codex']
        try:
            files = glob.glob(os.path.join(os.path.expanduser('~'), '.codex', 'sessions', '**', '*.jsonl'), recursive=True)
            if not files:
                return
            f = max(files, key=os.path.getmtime)
            with open(f, 'rb') as fh:
                fh.seek(0, 2); n = fh.tell(); fh.seek(max(0, n - 400000))
                lines = fh.read().decode('utf-8', 'ignore').splitlines()
            for ln in reversed(lines):
                if '"token_count"' not in ln:
                    continue
                try:
                    obj = json.loads(ln); p = obj.get('payload') or {}
                except ValueError:
                    continue
                info, rl = p.get('info') or {}, p.get('rate_limits') or {}
                wins = [w for w in (rl.get('primary'), rl.get('secondary')) if w]
                five = next((w for w in wins if 0 < float(w.get('window_minutes') or 0) <= 330), None)
                week = next((w for w in wins if float(w.get('window_minutes') or 0) > 330), None)
                a.s_pct, a.s_reset = (float(five.get('used_percent') or 0), float(five.get('resets_at') or 0)) if five else (None, 0.0)
                if week:
                    a.w_pct, a.w_reset = float(week.get('used_percent') or 0), float(week.get('resets_at') or 0)
                lt = info.get('last_token_usage') or {}
                if info.get('model_context_window') and lt:
                    a.ctx_used = int(lt.get('input_tokens') or 0) + int(lt.get('output_tokens') or 0)
                    a.ctx_max = int(info['model_context_window'])
                    a.ch_used = a.ctx_used; a.ch_ts = iso_ts(obj.get('timestamp')); a.ch_src = os.path.basename(f)
                a.source = 'codex sessions'
                a.updated = time.time()
                stat(a)
                break
        except Exception as e:
            log('codex: %r' % e)
        self.bus.changed.emit()


def fmt_left(ts):
    if not ts:
        return ''
    s = int(ts - time.time())
    if s <= 0:
        return 'сейчас'
    h, m = s // 3600, (s % 3600) // 60
    return '%d:%02d' % (h, m) if h < 48 else '%d дн' % (h // 24)


def fmt_date(ts):
    return datetime.fromtimestamp(ts).strftime('%d.%m %H:%M') if ts else ''


def cd_parts(ts):
    """1.3.7: обратный отсчёт до сброса сессии: ('2ч 59м', '12') - секунды рисуются мелко."""
    s = int(ts - time.time())
    if s <= 0:
        return ('0м', '')
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    if h >= 48:
        return ('%dд %dч' % (h // 24, h % 24), '')
    return (('%dч %02dм' % (h, m)) if h else ('%dм' % m), '%02d' % sec)


def small_font(f):
    sf = QFont(f)
    sz = f.pointSizeF()
    if sz > 0:
        sf.setPointSizeF(max(5.0, sz * 0.68))
    else:
        sf.setPixelSize(max(6, int(f.pixelSize() * 0.68)))
    return sf


def seg_w(fm, f, seg, norm=lambda t: t):
    t, _, blk = seg
    if isinstance(blk, tuple):   # живой отсчёт: место под '  88ч 88м' + мелкие '88'
        return fm.horizontalAdvance(('  ' if t else '') + '88ч 88м ') + QFontMetrics(small_font(f)).horizontalAdvance('88')
    return fm.horizontalAdvance(norm(t))


# ---------- окно подробностей ----------
class Details(QWidget):
    def __init__(self, dock, a):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)   # не Popup: Popup гаснет при любой смене активного окна
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setStyleSheet('QWidget{background:#0d0f12;color:#ddd;font:12px "Segoe UI"} QPushButton{background:#1b1e23;border:1px solid #444;border-radius:4px;padding:3px 8px}')
        self.dock = dock; self.a = a
        self.v = QVBoxLayout(self); self.v.setContentsMargins(10, 8, 10, 8); self.v.setSpacing(4)
        self._sig = None
        self.build()

    def signature(self):
        """Что видно в окне: перестраиваем, только если это изменилось (иначе окно мигает)."""
        a = self.a; ci = self.dock.chat_info(a)
        r = lambda x: None if x is None else round(x)
        return (r(a.s_pct), r(a.w_pct), a.ctx_used, a.ctx_max, int(time.time() // 60),
                (ci['used'] // 1000, ci['state'], ci['zone']) if ci else None)

    def build(self, force=False):
        sig = self.signature()
        if not force and sig == self._sig:
            return
        self._sig = sig
        self.setUpdatesEnabled(False)   # без промежуточных перерисовок: окно не «хлопает» при пересборке
        try:
            self._build_inner()
        finally:
            self.setUpdatesEnabled(True)

    @staticmethod
    def _clear(lay):
        while lay.count():
            it = lay.takeAt(0); w = it.widget(); sub = it.layout()
            if w is not None:
                w.setParent(None); w.deleteLater()
            elif sub is not None:
                Details._clear(sub)

    def _build_inner(self):
        """Заполнить окно свежими цифрами (вызывается при открытии и при обновлении данных)."""
        dock, a, v = self.dock, self.a, self.v
        self._clear(v)
        v.addWidget(QLabel('<b>%s</b>' % a.title))

        def bar(name, pct, extra, col=None, txt=None):
            if pct is None:
                return
            c = col or smooth_color(pct, LIM_STOPS).name()
            v.addWidget(QLabel('%s: <b style="color:%s">%s</b>' % (name, c, txt or ('%s%d%%' % ('~' if a.approx else '', round(pct))))))
            b = QLabel(); b.setFixedHeight(6)
            q = max(0.001, min(0.998, pct / 100.0))
            b.setStyleSheet('background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 %s,stop:%.3f %s,stop:%.3f #2a2d33,stop:1 #2a2d33);border-radius:3px' % (c, q, c, q + 0.001))
            v.addWidget(b)
            if extra:
                l = QLabel(extra); l.setStyleSheet('color:#999'); v.addWidget(l)
        bar('5-часовая сессия', a.s_pct, ('Сброс через %s (%s)' % (fmt_left(a.s_reset), datetime.fromtimestamp(a.s_reset).strftime('%H:%M'))) if a.s_reset else '')
        bar('Неделя', a.w_pct, ('Сброс: %s' % datetime.fromtimestamp(a.w_reset).strftime('%d.%m в %H:%M')) if a.w_reset else '')
        if a.ctx_used and a.ctx_max:
            bar('Окно контекста', 100.0 * a.ctx_used / a.ctx_max, '%d тыс. из %d тыс. токенов' % (a.ctx_used // 1000, a.ctx_max // 1000))
        ci = dock.chat_info(a)
        if ci:
            warn = ' — пора в новый чат!' if ci['zone'] == 3 else ''
            bar('Токены в этом чате', min(100.0, 100.0 * ci['used'] / ci['limit']),
                '%d тыс. из %d тыс. (предел меняется в настройках)%s' % (ci['used'] // 1000, ci['limit'] // 1000, warn),
                smooth_color(min(100.0, 100.0 * ci['used'] / ci['limit']), TOK_STOPS).name(), '%s%d тыс.' % ('~' if ci.get('approx') else '', ci['used'] // 1000))
            if ci['state'] == 'dead':
                v.addWidget(QLabel('Кэш: <b style="color:#8a8f98">остыл</b> — следующий ход заново читает весь чат, это дороже'))
            elif ci['state']:
                left = ci['left']
                bar('Кэш', 100.0 * left / ci['ttl'], 'Осталось %d мин из %d. Любой ход в чате обновляет кэш.' % (round(left / 60), round(ci['ttl'] / 60)),
                    smooth_color(100.0 - 100.0 * max(0.0, left) / ci['ttl'], CACHE_STOPS).name(), '%d мин' % max(1, round(left / 60)))
        if a.s_pct is None and a.w_pct is None:
            v.addWidget(QLabel('Нет данных. Правый клик → «Инструкция»: как подключить аккаунт.'))
        h = QHBoxLayout()
        b1 = QPushButton('Обновить'); b1.clicked.connect(lambda: (dock.engine.refresh(), QTimer.singleShot(2500, lambda: safe_call(self.build, True))))
        b2 = QPushButton('Инструкция'); b2.clicked.connect(lambda: (self.close(), dock.show_readme()))
        h.addWidget(b1); h.addWidget(b2); v.addLayout(h)
        if a.updated:
            u = QLabel('Обновлено %s · %s' % (datetime.fromtimestamp(a.updated).strftime('%H:%M:%S'), a.source)); u.setStyleSheet('color:#666;font-size:10px'); v.addWidget(u)
        self.adjustSize()

    def mouseDoubleClickEvent(self, e):   # двойной клик по окну подробностей — свернуть
        self.close()

    def closeEvent(self, e):
        if self.dock._det.get(self.a.key) is self:
            self.dock._det.pop(self.a.key, None)
        super().closeEvent(e)


def _ensure_ui_icons():
    """Создаёт крошечные иконки галочки и стрелки в %APPDATA%\\AIWidgetDock для чётких чекбоксов и списков."""
    chk = os.path.join(DATA, 'ui_check.png')
    arr = os.path.join(DATA, 'ui_arrow.png')
    try:
        if not os.path.exists(chk):
            pm = QPixmap(14, 14); pm.fill(Qt.GlobalColor.transparent)
            p = QPainter(pm); p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor('#FFFFFF'), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawLine(QPointF(3.0, 7.2), QPointF(5.8, 10.2))
            p.drawLine(QPointF(5.8, 10.2), QPointF(11.0, 4.0))
            p.end(); pm.save(chk, 'PNG')
        if not os.path.exists(arr):
            pm = QPixmap(12, 12); pm.fill(Qt.GlobalColor.transparent)
            p = QPainter(pm); p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor('#94A3B8'), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawLine(QPointF(2.5, 4.5), QPointF(6.0, 8.0))
            p.drawLine(QPointF(6.0, 8.0), QPointF(9.5, 4.5))
            p.end(); pm.save(arr, 'PNG')
    except Exception:
        pass
    return chk.replace('\\', '/'), arr.replace('\\', '/')


def dialog_qss():
    chk, arr = _ensure_ui_icons()
    return """
QDialog { background: #14171D; color: #E6EAF2; font-family: "Segoe UI"; font-size: 13px; }
QLabel { color: #E6EAF2; background: transparent; }
QLabel#title { font-size: 17px; font-weight: 600; color: #F8FAFC; }
QLabel#subtitle { font-size: 12px; color: #8B949E; }
QLabel#secTitle { font-size: 11px; font-weight: 700; color: #94A3B8; text-transform: uppercase; letter-spacing: 0.5px; }
QLabel#muted { font-size: 11px; color: #8B949E; }
QLabel#badge { background: #222733; border: 1px solid #303746; border-radius: 6px; padding: 2px 10px; font-size: 11px; color: #9FB0C7; }
QFrame#card { background: #1B1F28; border: 1px solid #2A3140; border-radius: 10px; }
QFrame#infoBanner { background: #162235; border: 1px solid #26426B; border-radius: 8px; }
QTabWidget::pane { border: 1px solid #2A3140; border-radius: 10px; background: #1B1F28; top: -1px; padding: 4px; }
QTabBar::tab { background: #14171D; color: #8B949E; border: 1px solid transparent; padding: 7px 14px; margin-right: 4px; border-top-left-radius: 8px; border-top-right-radius: 8px; font-weight: 500; }
QTabBar::tab:selected { background: #1B1F28; color: #F8FAFC; border: 1px solid #2A3140; border-bottom-color: #1B1F28; }
QTabBar::tab:hover:!selected { color: #CBD5E1; background: #191D26; }
QComboBox, QSpinBox { background: #13161C; color: #F1F5F9; border: 1px solid #2F3748; border-radius: 6px; padding: 5px 10px; min-height: 22px; }
QComboBox:hover, QSpinBox:hover { border-color: #4B5B78; }
QComboBox:focus, QSpinBox:focus { border-color: #3B82F6; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { image: url("__ARR__"); width: 12px; height: 12px; }
QComboBox QAbstractItemView { background: #1B1F28; color: #F1F5F9; border: 1px solid #303746; selection-background-color: #2563EB; }
QCheckBox { spacing: 8px; color: #E2E8F0; padding: 2px 0; }
QCheckBox:disabled { color: #5B6472; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #3E485C; background: #12151B; }
QCheckBox::indicator:hover { border-color: #60A5FA; }
QCheckBox::indicator:checked { background: #2563EB; border-color: #3B82F6; image: url("__CHK__"); }
QPushButton { background: #232936; color: #E2E8F0; border: 1px solid #343D4F; border-radius: 7px; padding: 6px 14px; font-weight: 500; }
QPushButton:hover { background: #2B3242; border-color: #4B5770; }
QPushButton:pressed { background: #1E232E; }
QPushButton#primary { background: #2563EB; color: #FFFFFF; border: 1px solid #3B82F6; font-weight: 600; }
QPushButton#primary:hover { background: #1D4ED8; }
QPushButton#seg { background: #13161C; color: #94A3B8; border: 1px solid #2C3444; border-radius: 6px; padding: 5px 10px; font-size: 12px; }
QPushButton#seg:hover { color: #E2E8F0; border-color: #475569; }
QPushButton#seg:checked { background: #1E3A5F; color: #FFFFFF; border: 1px solid #3B82F6; font-weight: 600; }
QPushButton#seg:disabled { color: #475569; background: #111318; border-color: #202530; }
QSlider::groove:horizontal { height: 5px; background: #2A3140; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #3B82F6; border-radius: 2px; }
QSlider::handle:horizontal { width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; background: #F8FAFC; border: 2px solid #3B82F6; }
""".replace('__CHK__', chk).replace('__ARR__', arr)


class PreviewCanvas(QWidget):
    """Живой предпросмотр виджета: рисует миниатюру тем же движком, что и сам Dock."""
    def __init__(self, dock, mode='demo', size_label=None):
        super().__init__()
        self.dock = dock; self.mode = mode; self.size_label = size_label
        self.setMinimumHeight(112)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.refresh_size()

    def refresh_size(self):
        if self.size_label is None:
            return
        states = [self.dock.st[k] for k in self.dock.ORDER if self.dock.st[k].running] if self.mode == 'live' else self._demo_states()
        w, h, _, _ = self.dock.compute_layout(states)
        self.size_label.setText('%d × %d px' % (int(w), int(h)))

    def _demo_states(self):
        now = time.time()
        specs = [
            ('claude', 'Claude', 24.0, now + 2 * 3600 + 44 * 60 + 18, 41.0, now + 3 * 86400, 187000, now - 360, 3600, None, None),
            ('codex', 'Codex', 62.0, now + 1 * 3600 + 15 * 60 + 42, 18.0, now + 5 * 86400, 315000, now - 480, 600, None, None),
            ('antigravity', 'Antigravity', 8.0, now + 4 * 3600 + 5 * 60, 12.0, now + 6 * 86400, None, 0.0, 0, 120000, 1000000),
        ]
        out = []
        for k, t, sp, sr, wp, wr, cu, ct, cttl, xused, xmax in specs:
            if not self.dock.cfg['show'].get(k, True):
                continue
            a = AIState(k, t, self.dock.st[k].icon)
            a.running = True; a.s_pct = sp; a.s_reset = sr; a.w_pct = wp; a.w_reset = wr
            a.ch_used = cu; a.ch_ts = ct; a.ch_ttl = cttl; a.ctx_used = xused; a.ctx_max = xmax
            out.append(a)
        if not out:
            k, t, sp, sr, wp, wr, cu, ct, cttl, xused, xmax = specs[0]
            a = AIState(k, t, self.dock.st[k].icon)
            a.running = True; a.s_pct = sp; a.s_reset = sr; a.w_pct = wp; a.w_reset = wr
            a.ch_used = cu; a.ch_ts = ct; a.ch_ttl = cttl
            out.append(a)
        return out

    def set_mode(self, mode):
        self.mode = mode; self.update()

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        r = self.rect().adjusted(1, 1, -1, -1)
        th = self.dock.theme()
        bg_c = QColor(208, 214, 224) if th.get('darken') else QColor(18, 22, 30)
        dot_c = QColor(180, 188, 200) if th.get('darken') else QColor(36, 43, 56)
        path = QPainterPath(); path.addRoundedRect(QRectF(r), 8, 8)
        p.fillPath(path, bg_c); p.setPen(QPen(QColor('#2E3748'), 1)); p.drawPath(path)
        p.save(); p.setClipPath(path)
        p.setPen(dot_c)
        for gx in range(12, r.width(), 16):
            for gy in range(12, r.height(), 16):
                p.drawPoint(gx, gy)
        if self.mode == 'live':
            states = [self.dock.st[k] for k in self.dock.ORDER if self.dock.st[k].running]
        else:
            states = self._demo_states()
        w, h, cells, seps = self.dock.compute_layout(states)
        if self.size_label is not None:
            self.size_label.setText('%d × %d px' % (int(w), int(h)))
        avail_w = max(40, r.width() - 24); avail_h = max(30, r.height() - 16)
        sc = min(1.0, avail_w / max(1.0, w), avail_h / max(1.0, h))
        p.translate(r.center().x() - w * sc / 2.0, r.center().y() - h * sc / 2.0)
        if sc < 0.999:
            p.scale(sc, sc)
        self.dock.draw_widget_body(p, w, h, cells, seps, blink_on=True)
        p.restore()


# ---------- настройки ----------
class Settings(QDialog):
    def __init__(self, dock, parent=None):
        super().__init__(parent or dock)
        self.dock = dock; c = dock.cfg
        self.setWindowTitle('AIWidgetDock — настройки')
        self.setMinimumWidth(720)
        self.setStyleSheet(dialog_qss())

        root = QVBoxLayout(self); root.setContentsMargins(16, 14, 16, 14); root.setSpacing(12)
        hdr = QHBoxLayout()
        ht = QVBoxLayout(); ht.setSpacing(2)
        t1 = QLabel('Настройки виджета'); t1.setObjectName('title')
        t2 = QLabel('Внешний вид, сигналы кэша и поведение на экране'); t2.setObjectName('subtitle')
        ht.addWidget(t1); ht.addWidget(t2)
        hdr.addLayout(ht, 1)
        if parent is None:
            b_view = QPushButton('Конструктор вида…'); b_view.clicked.connect(self._open_builder)
            hdr.addWidget(b_view)
        root.addLayout(hdr)

        self.tabs = QTabWidget(); self.tabs.setUsesScrollButtons(False); root.addWidget(self.tabs)

        # --- Вкладка 1: Вид и шрифт ---
        t_vis = QWidget(); vl = QVBoxLayout(t_vis); vl.setContentsMargins(12, 12, 12, 12); vl.setSpacing(10)
        p_head = QHBoxLayout()
        plab = QLabel('ПРЕДПРОСМОТР'); plab.setObjectName('secTitle'); plab.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._sz_badge = QLabel(''); self._sz_badge.setObjectName('badge'); self._sz_badge.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        p_head.addWidget(plab); p_head.addStretch(1); p_head.addWidget(self._sz_badge)
        vl.addLayout(p_head)
        self.preview = PreviewCanvas(dock, 'demo', self._sz_badge); self.preview.setFixedHeight(112)
        vl.addWidget(self.preview)

        grid = QHBoxLayout(); grid.setSpacing(10)
        c1 = QFrame(); c1.setObjectName('card'); f1 = QFormLayout(c1); f1.setContentsMargins(12, 10, 12, 10); f1.setSpacing(8)
        l1 = QLabel('ТЕКСТ И РАЗМЕР'); l1.setObjectName('secTitle'); f1.addRow(l1)
        self.font = QComboBox(); self.font.addItems(FONTS); self.font.setCurrentText(c['font']); f1.addRow('Шрифт', self.font)
        self.bold = QCheckBox('Жирный'); self.bold.setChecked(c['bold'])
        self.ital = QCheckBox('Курсив'); self.ital.setChecked(c['italic'])
        self.upper = QCheckBox('ПРОПИСНЫЕ'); self.upper.setChecked(c['upper'])
        h_sty = QHBoxLayout(); h_sty.setSpacing(10)
        for x in (self.bold, self.ital, self.upper):
            h_sty.addWidget(x)
        f1.addRow('Стиль', h_sty)

        def sl_row(form, label, lo, hi, val, suffix):
            box = QHBoxLayout(); box.setSpacing(8)
            s = QSlider(Qt.Orientation.Horizontal); s.setRange(lo, hi); s.setValue(int(val))
            v = QLabel('%d%s' % (int(val), suffix)); v.setMinimumWidth(46); v.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            s.valueChanged.connect(lambda x, lbl=v, sf=suffix: (lbl.setText('%d%s' % (x, sf)), self.apply()))
            box.addWidget(s, 1); box.addWidget(v)
            form.addRow(label, box)
            return s

        self.size = sl_row(f1, 'Размер текста', 9, 16, c['size'], ' px')
        self.scale = sl_row(f1, 'Масштаб', 70, 200, c['scale'], '%')
        self.icon = sl_row(f1, 'Значки', 12, 32, c['icon'], ' px')
        grid.addWidget(c1, 3)

        c2 = QFrame(); c2.setObjectName('card'); f2 = QFormLayout(c2); f2.setContentsMargins(12, 10, 12, 10); f2.setSpacing(8)
        l2 = QLabel('ФОН ПАНЕЛИ'); l2.setObjectName('secTitle'); f2.addRow(l2)
        self.bg = QComboBox(); self.bg.addItems(['Чёрный', 'Полупрозрачный', 'Без фона (только текст)'])
        self.bg.setCurrentIndex({'black': 0, 'semi': 1, 'none': 2}.get(c['bg'], 0)); f2.addRow('Режим', self.bg)
        self.alpha = sl_row(f2, 'Плотность', 0, 100, c['bg_alpha'], '%')
        hint_bg = QLabel('В режиме «Без фона» текст обводится тёмным контуром, чтобы читаться на любых обоях.')
        hint_bg.setObjectName('muted'); hint_bg.setWordWrap(True); f2.addRow(hint_bg)
        grid.addWidget(c2, 2)
        vl.addLayout(grid)
        vl.addStretch(1)
        self.tabs.addTab(t_vis, 'Вид и шрифт')

        # --- Вкладка 2: Кэш, чат и сигналы ---
        t_sig = QWidget(); sl = QVBoxLayout(t_sig); sl.setContentsMargins(12, 12, 12, 12); sl.setSpacing(10)
        ban = QFrame(); ban.setObjectName('infoBanner'); bl = QVBoxLayout(ban); bl.setContentsMargins(12, 8, 12, 8)
        bt = QLabel('Кэш Claude живёт 5 минут или 1 час. Если до его остывания отправить любой запрос (хоть точку «.»), '
                    'Claude не перечитывает весь чат заново и не теряет контекст. Каждое предупреждение ниже можно включать и отключать.')
        bt.setWordWrap(True); bt.setStyleSheet('color:#BFDBFE;font-size:12px'); bl.addWidget(bt)
        sl.addWidget(ban)

        cs1 = QFrame(); cs1.setObjectName('card'); cs1l = QVBoxLayout(cs1); cs1l.setContentsMargins(12, 10, 12, 10); cs1l.setSpacing(6)
        ls1 = QLabel('СИГНАЛЫ И УВЕДОМЛЕНИЯ'); ls1.setObjectName('secTitle'); cs1l.addWidget(ls1)
        self.chat_cb = QCheckBox('Показывать блок чата (токены и таймер кэша)'); self.chat_cb.setChecked(c.get('chat_line', True)); self.chat_cb.toggled.connect(self.apply); cs1l.addWidget(self.chat_cb)
        self.cnot_cb = QCheckBox('Уведомлять при остывании кэша (напомнить отправить «.» до сброса)'); self.cnot_cb.setChecked(c.get('cache_notify', True)); self.cnot_cb.toggled.connect(self.apply); cs1l.addWidget(self.cnot_cb)
        self.xnot_cb = QCheckBox('Уведомлять при заполнении контекста (пора в новый чат)'); self.xnot_cb.setChecked(c.get('ctx_notify', True)); self.xnot_cb.toggled.connect(self.apply); cs1l.addWidget(self.xnot_cb)
        snd_row = QHBoxLayout()
        self.snd_cb = QCheckBox('Звуковой сигнал (писк) при напоминаниях'); self.snd_cb.setChecked(c.get('sound', True)); self.snd_cb.toggled.connect(self.apply)
        b_snd = QPushButton('Проверить звук'); b_snd.clicked.connect(self._test_beep)
        snd_row.addWidget(self.snd_cb, 1); snd_row.addWidget(b_snd); cs1l.addLayout(snd_row)
        sl.addWidget(cs1)

        cs2 = QFrame(); cs2.setObjectName('card'); cs2g = QGridLayout(cs2); cs2g.setContentsMargins(12, 10, 12, 10); cs2g.setSpacing(8)
        ls2 = QLabel('СРОК КЭША И ПРЕДЕЛЫ ЧАТА'); ls2.setObjectName('secTitle'); cs2g.addWidget(ls2, 0, 0, 1, 4)
        for col_i, (k, t) in enumerate((('claude', 'Claude'), ('codex', 'Codex'))):
            cb = QComboBox()
            for lab, val in TTLS:
                cb.addItem(lab, val)
            cb.setCurrentIndex(max(0, cb.findData(str(c.get('ttl', {}).get(k, 'auto'))))); cb.currentIndexChanged.connect(self.apply)
            setattr(self, 'ttl_' + k, cb)
            cs2g.addWidget(QLabel('Кэш ' + t + ':'), 1, col_i * 2)
            cs2g.addWidget(cb, 1, col_i * 2 + 1)
        for idx, (k, t) in enumerate((('claude', 'Claude'), ('codex', 'Codex'), ('antigravity', 'Antigravity'), ('grok', 'Grok'))):
            sb = QSpinBox(); sb.setRange(50, 2000); sb.setSingleStep(50); sb.setSuffix(' тыс.')
            sb.setValue(int(c.get('chat_limit', {}).get(k, DEFAULTS['chat_limit'][k]))); sb.valueChanged.connect(self.apply)
            setattr(self, 'lim_' + k, sb)
            row = 2 + idx // 2; col_i = (idx % 2) * 2
            cs2g.addWidget(QLabel('Чат ' + t + ':'), row, col_i)
            cs2g.addWidget(sb, row, col_i + 1)
        sl.addWidget(cs2)
        self.tabs.addTab(t_sig, 'Кэш и сигналы')

        # --- Вкладка 3: Программы и поведение ---
        t_app = QWidget(); al = QVBoxLayout(t_app); al.setContentsMargins(12, 12, 12, 12); al.setSpacing(10)
        ca1 = QFrame(); ca1.setObjectName('card'); ca1g = QGridLayout(ca1); ca1g.setContentsMargins(12, 10, 12, 10); ca1g.setSpacing(8)
        la1 = QLabel('КАКИЕ ИИ ПОКАЗЫВАТЬ'); la1.setObjectName('secTitle'); ca1g.addWidget(la1, 0, 0, 1, 2)
        for idx, (k, t) in enumerate((('claude', 'Claude'), ('codex', 'Codex'), ('antigravity', 'Antigravity'), ('grok', 'Grok'))):
            cb = QCheckBox('Показывать ' + t); cb.setChecked(c['show'].get(k, True)); cb.toggled.connect(self.apply)
            setattr(self, 'sh_' + k, cb); ca1g.addWidget(cb, 1 + idx // 2, idx % 2)
        al.addWidget(ca1)

        ca2 = QFrame(); ca2.setObjectName('card'); ca2l = QVBoxLayout(ca2); ca2l.setContentsMargins(12, 10, 12, 10); ca2l.setSpacing(6)
        la2 = QLabel('ОКНО И ЗАПУСК'); la2.setObjectName('secTitle'); ca2l.addWidget(la2)
        self.always_vis = QCheckBox('Всегда держать виджет на экране (не прятать в трей при сворачивании ИИ)')
        self.always_vis.setChecked(not c.get('hide_min', False)); self.always_vis.toggled.connect(self.apply); ca2l.addWidget(self.always_vis)
        self.pin_cb = QCheckBox('Держать окно подробностей открытым'); self.pin_cb.setChecked(c.get('details_pin', True)); self.pin_cb.toggled.connect(self.apply); ca2l.addWidget(self.pin_cb)
        self.lock_cb = QCheckBox('Закрепить положение виджета на экране'); self.lock_cb.setChecked(c.get('locked', False)); self.lock_cb.toggled.connect(self.apply); ca2l.addWidget(self.lock_cb)
        self.auto_cb = QCheckBox('Запускать вместе с Windows'); self.auto_cb.setChecked(dock.autostart_on()); self.auto_cb.toggled.connect(lambda on: dock.set_autostart(bool(on))); ca2l.addWidget(self.auto_cb)
        self.upd_cb = QCheckBox('Автоматически проверять и устанавливать обновления'); self.upd_cb.setChecked(not c.get('no_auto_update', False)); self.upd_cb.toggled.connect(self.apply); ca2l.addWidget(self.upd_cb)
        al.addWidget(ca2)
        al.addStretch(1)
        self.tabs.addTab(t_app, 'Поведение и ИИ')

        self.font.currentIndexChanged.connect(self.apply); self.bg.currentIndexChanged.connect(self.apply)
        for w in (self.bold, self.ital, self.upper):
            w.toggled.connect(self.apply)

        hb = QHBoxLayout()
        r = QPushButton('Сбросить (Как было)'); r.clicked.connect(self.reset)
        ok = QPushButton('Готово'); ok.setObjectName('primary'); ok.clicked.connect(self.accept)
        hb.addWidget(r); hb.addStretch(1); hb.addWidget(ok)
        root.addLayout(hb)

    def _open_builder(self):
        Builder(self.dock, self).exec()
        self.preview.refresh_size(); self.preview.update()

    def _test_beep(self):
        def run():
            try:
                import winsound
                winsound.Beep(1000, 170)
            except Exception:
                pass
        threading.Thread(target=run, daemon=True).start()

    def apply(self, *_):
        c = self.dock.cfg
        c.update({'font': self.font.currentText(), 'bold': self.bold.isChecked(), 'italic': self.ital.isChecked(), 'upper': self.upper.isChecked(),
                  'size': self.size.value(), 'scale': self.scale.value(), 'icon': self.icon.value(), 'bg': ['black', 'semi', 'none'][self.bg.currentIndex()],
                  'bg_alpha': self.alpha.value()})
        for k in ('claude', 'codex', 'antigravity', 'grok'):
            c['show'][k] = getattr(self, 'sh_' + k).isChecked()
        c['chat_line'] = self.chat_cb.isChecked()
        c['cache_notify'] = self.cnot_cb.isChecked()
        c['ctx_notify'] = self.xnot_cb.isChecked()
        c['sound'] = self.snd_cb.isChecked()
        c['hide_min'] = not self.always_vis.isChecked()
        c['details_pin'] = self.pin_cb.isChecked()
        c['locked'] = self.lock_cb.isChecked()
        c['no_auto_update'] = not self.upd_cb.isChecked()
        c['chat_limit'] = {k: getattr(self, 'lim_' + k).value() for k in ('claude', 'codex', 'antigravity', 'grok')}
        c['ttl'] = {k: getattr(self, 'ttl_' + k).currentData() for k in ('claude', 'codex')}
        save_cfg(c); self.dock.check_procs(); self.dock.relayout(); self.preview.update()

    def reset(self):
        if QMessageBox.question(self, APP, 'Сбросить все настройки виджета к стандартным?') != QMessageBox.StandardButton.Yes:
            return
        keep = {k: self.dock.cfg[k] for k in ('x', 'y', 'first_run') if k in self.dock.cfg}
        self.dock.cfg = json.loads(json.dumps(DEFAULTS)); self.dock.cfg.update(keep)
        save_cfg(self.dock.cfg); self.dock.relayout(); self.close()


README = """<h3>AIWidgetDock — виджет лимитов ИИ</h3>
<p>Маленький блок на рабочем столе. Для каждого запущенного ИИ — две строки:
<b>верхняя</b> — 5-часовой лимит (процент и сколько осталось до сброса: 2ч 15м),
<b>нижняя</b> — недельный лимит (процент, дата и час сброса).
Цвет цифр: зелёный 0–25%, жёлтый 25–55%, оранжевый 55–90%, красный от 90%. Тонкие линии, длина которых равна проценту, включаются в конструкторе вида.</p>
<h4>Установка (с 1.3.4)</h4><ol><li>Запустите <b>AIWidgetDock.exe</b> откуда угодно. Он сам перенесёт себя в постоянную папку
%LOCALAPPDATA%\\Programs\\AIWidgetDock_Widget, создаст ярлык <b>AIWidgetDock</b> на рабочем столе и в меню «Пуск» и включит запуск вместе с Windows.</li>
<li>Если виджет не видно — нажмите ярлык AIWidgetDock ещё раз или кликните значок в трее (у часов): виджет покажется сразу.</li>
<li>Обновления приходят сами (проверка при запуске и раз в 2 часа). После обновления у часов появится сообщение «что нового».</li></ol>
<h4>Строка «чат» и кэш (особенно для Claude)</h4>
<p>Справа от лимитов, за вертикальной перегородкой, показан <b>текущий чат</b>: сверху токены («187k/400k»), снизу обратный отсчёт кэша («кэш 54м»). Старый вид, где чат идёт третьей строкой, включается в конструкторе.
<b>Кэш</b> — сколько минут ИИ читает ваш чат из дешёвой памяти (5 мин или 1 час). Каждый ход обновляет отсчёт. Когда остаётся мало времени, цифра краснеет и мигает,
а за последние минуты появляется «ХОД!»: всплывает уведомление и (если включён звук) звучит сигнал. Достаточно отправить точку «.» или любой короткий запрос, чтобы Claude не потерял кэш и не перечитывал всю историю заново. Все сигналы и уведомления легко включаются и выключаются в Настройках («Кэш, чат и сигналы»).
<b>Токены</b> — заполнение окна чата: зелёный до 150k, жёлтый до 300k, оранжевый до 350k, красный выше. В красной зоне цифра мигает: пора переходить в новый чат.</p>
<h4>Конструктор вида с предпросмотром (новое в 1.3.9)</h4>
<p>Правый клик → «Конструктор вида…». Сверху сразу показана живая миниатюра виджета: любые галочки, форма, тема или линии мгновенно видны прямо в окне.
По умолчанию виджет всегда держится на экране и поверх окон (не пропадает в трей при сворачивании программ ИИ; при желании режим скрытия включается в Настройках или меню).</p>
<h4>Подключение аккаунтов</h4><ul>
<li><b>Claude</b> — откройте Claude Desktop и войдите в аккаунт (или войдите на claude.ai в Chrome / Firefox).</li>
<li><b>Codex</b> — войдите в приложение Codex и сделайте хотя бы один запрос.</li>
<li><b>Antigravity</b> — откройте Antigravity и войдите в аккаунт Google.</li>
<li><b>Grok</b> — примерный расход со знаком «~».</li></ul>
<p>Настройки и статистика: %APPDATA%\\AIWidgetDock.</p>"""


# ---------- конструктор вида ----------
class Builder(QDialog):
    def __init__(self, dock, parent=None):
        super().__init__(parent or dock)
        self.dock = dock; self._lock = False
        self.setWindowTitle('AIWidgetDock — конструктор вида')
        self.setMinimumWidth(740)
        self.setStyleSheet(dialog_qss())

        root = QVBoxLayout(self); root.setContentsMargins(16, 14, 16, 14); root.setSpacing(10)

        # Шапка
        hdr = QHBoxLayout()
        ht = QVBoxLayout(); ht.setSpacing(2)
        t1 = QLabel('Конструктор вида'); t1.setObjectName('title')
        t2 = QLabel('Меняйте галочки и тему — миниатюра сразу показывает, как будет выглядеть виджет'); t2.setObjectName('subtitle')
        ht.addWidget(t1); ht.addWidget(t2)
        hdr.addLayout(ht, 1)
        if parent is None:
            b_set = QPushButton('Шрифт, фон и сигналы…'); b_set.clicked.connect(self._open_settings)
            hdr.addWidget(b_set)
        root.addLayout(hdr)

        # Карточка живого предпросмотра
        p_card = QFrame(); p_card.setObjectName('card'); pl = QVBoxLayout(p_card); pl.setContentsMargins(12, 10, 12, 10); pl.setSpacing(6)
        ph = QHBoxLayout()
        p_title = QLabel('ПРЕДПРОСМОТР В РЕАЛЬНОМ ВРЕМЕНИ'); p_title.setObjectName('secTitle')
        self.sz_badge = QLabel(''); self.sz_badge.setObjectName('badge')
        self._btn_demo = QPushButton('Демо-данные'); self._btn_demo.setObjectName('seg'); self._btn_demo.setCheckable(True); self._btn_demo.setChecked(True)
        self._btn_live = QPushButton('Живые ИИ'); self._btn_live.setObjectName('seg'); self._btn_live.setCheckable(True)
        mg = QButtonGroup(self); mg.setExclusive(True); mg.addButton(self._btn_demo); mg.addButton(self._btn_live)
        self._btn_demo.clicked.connect(lambda: self.preview.set_mode('demo'))
        self._btn_live.clicked.connect(lambda: self.preview.set_mode('live'))
        ph.addWidget(p_title); ph.addStretch(1); ph.addWidget(self.sz_badge); ph.addWidget(self._btn_demo); ph.addWidget(self._btn_live)
        pl.addLayout(ph)
        self.preview = PreviewCanvas(dock, 'demo', self.sz_badge); self.preview.setFixedHeight(124)
        pl.addWidget(self.preview)
        root.addWidget(p_card)

        # Карточка: Быстрый выбор (набор, форма, тема)
        q_card = QFrame(); q_card.setObjectName('card'); qg = QGridLayout(q_card); qg.setContentsMargins(12, 10, 12, 10); qg.setSpacing(8)
        self.preset = QComboBox(); self.preset.addItems([n for n, _ in PRESETS] + ['Свой']); self.preset.activated.connect(self.on_preset)
        qg.addWidget(QLabel('Готовый набор'), 0, 0)
        qg.addWidget(self.preset, 0, 1)

        qg.addWidget(QLabel('Форма'), 1, 0)
        sh_box = QHBoxLayout(); sh_box.setSpacing(6)
        self.shape_btns = {}; sg_grp = QButtonGroup(self); sg_grp.setExclusive(True)
        for key, lab in (('stack', 'Столбик'), ('strip', 'Полоса в ряд'), ('grid', 'Квадрат 2×2')):
            b = QPushButton(lab); b.setObjectName('seg'); b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key: self._pick_shape(k))
            sg_grp.addButton(b); sh_box.addWidget(b); self.shape_btns[key] = b
        sh_box.addStretch(1)
        qg.addLayout(sh_box, 1, 1)

        qg.addWidget(QLabel('Тема'), 2, 0)
        th_box = QHBoxLayout(); th_box.setSpacing(6)
        self.theme_btns = {}; tg_grp = QButtonGroup(self); tg_grp.setExclusive(True)
        for key, t in THEMES.items():
            b = QPushButton(t['label']); b.setObjectName('seg'); b.setCheckable(True)
            pm = QPixmap(14, 14); pm.fill(Qt.GlobalColor.transparent)
            pt = QPainter(pm); pt.setRenderHint(QPainter.RenderHint.Antialiasing)
            pt.setPen(QPen(QColor(*t['border']), 1.2))
            pt.setBrush(QColor(*t['bg']))
            pt.drawRoundedRect(QRectF(1, 1, 12, 12), 4, 4); pt.end()
            b.setIcon(QIcon(pm))
            b.clicked.connect(lambda _=False, k=key: self._pick_theme(k))
            tg_grp.addButton(b); th_box.addWidget(b); self.theme_btns[key] = b
        th_box.addStretch(1)
        qg.addLayout(th_box, 2, 1)
        qg.setColumnStretch(1, 1)
        root.addWidget(q_card)

        # Две колонки: Элементы на экране + Компоновка и линии
        cols = QHBoxLayout(); cols.setSpacing(10)

        e_card = QFrame(); e_card.setObjectName('card'); ev = QVBoxLayout(e_card); ev.setContentsMargins(12, 10, 12, 10); ev.setSpacing(6)
        el_t = QLabel('ЧТО ПОКАЗЫВАТЬ НА ВИДЖЕТЕ'); el_t.setObjectName('secTitle'); ev.addWidget(el_t)
        eg = QGridLayout(); eg.setHorizontalSpacing(14); eg.setVerticalSpacing(4)
        self.cb = {}
        left_els = [
            ('icon', 'Значок ИИ'),
            ('dot', 'Цветная точка у цифр'),
            ('session', 'Строка 5 часов'),
            ('time', 'Время до сброса 5 ч'),
            ('week', 'Строка недели'),
            ('date', 'Дата сброса недели'),
            ('pct', 'Проценты'),
            ('time_short', 'Короткое время (4ч)'),
        ]
        right_els = [
            ('chat', 'Блок текущего чата'),
            ('tokens', 'Токены чата'),
            ('cache', 'Таймер кэша'),
        ]
        for row_i, (key, lab) in enumerate(left_els):
            c = QCheckBox(lab); c.toggled.connect(self.on_change); self.cb[key] = c
            eg.addWidget(c, row_i // 2, row_i % 2)
        sep_line = QFrame(); sep_line.setFrameShape(QFrame.Shape.HLine); sep_line.setStyleSheet('color:#2A3140;background:#2A3140;max-height:1px;')
        ev.addLayout(eg)
        ev.addWidget(sep_line)
        cg_row = QHBoxLayout(); cg_row.setSpacing(12)
        for key, lab in right_els:
            c = QCheckBox(lab); c.toggled.connect(self.on_change); self.cb[key] = c; cg_row.addWidget(c)
        cg_row.addStretch(1)
        ev.addLayout(cg_row)
        ev.addStretch(1)
        cols.addWidget(e_card, 3)

        l_card = QFrame(); l_card.setObjectName('card'); lv = QVBoxLayout(l_card); lv.setContentsMargins(12, 10, 12, 10); lv.setSpacing(8)
        lt = QLabel('КОМПОНОВКА И ЛИНИИ'); lt.setObjectName('secTitle'); lv.addWidget(lt)

        lv.addWidget(QLabel('Где показывать блок чата:'))
        cp_box = QHBoxLayout(); cp_box.setSpacing(6)
        self.chatpos_btns = {}; cpg = QButtonGroup(self); cpg.setExclusive(True)
        for key, lab in (('side', 'Справа блоком'), ('row', '3-й строкой снизу')):
            b = QPushButton(lab); b.setObjectName('seg'); b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key: self._pick_chatpos(k))
            cpg.addButton(b); cp_box.addWidget(b); self.chatpos_btns[key] = b
        lv.addLayout(cp_box)

        c_bars = QCheckBox('Тонкие линии-индикаторы'); c_bars.toggled.connect(self.on_change); self.cb['bars'] = c_bars
        lv.addWidget(c_bars)

        bp_box = QHBoxLayout(); bp_box.setSpacing(6)
        self.bpos_btns = {}; bpg = QButtonGroup(self); bpg.setExclusive(True)
        for key, lab in (('right', 'Справа'), ('below', 'Под цифрами'), ('only', 'Без цифр')):
            b = QPushButton(lab); b.setObjectName('seg'); b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key: self._pick_bpos(k))
            bpg.addButton(b); bp_box.addWidget(b); self.bpos_btns[key] = b
        lv.addLayout(bp_box)

        bw_row = QHBoxLayout(); bw_row.setSpacing(8)
        self.bw_lbl = QLabel('Длина:'); bw_row.addWidget(self.bw_lbl)
        self.bw = QSlider(Qt.Orientation.Horizontal); self.bw.setRange(20, 120); self.bw.valueChanged.connect(self.on_change)
        self.bw_val = QLabel('36 px'); self.bw_val.setMinimumWidth(42); self.bw_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        bw_row.addWidget(self.bw, 1); bw_row.addWidget(self.bw_val)
        lv.addLayout(bw_row)
        lv.addStretch(1)
        cols.addWidget(l_card, 2)

        root.addLayout(cols)

        # Кнопки снизу
        hb = QHBoxLayout()
        r = QPushButton('Как было (Стандарт)'); r.clicked.connect(self.reset)
        ok = QPushButton('Готово'); ok.setObjectName('primary'); ok.clicked.connect(self.accept)
        hb.addWidget(r); hb.addStretch(1); hb.addWidget(ok)
        root.addLayout(hb)
        self.sync()
        self._pt = QTimer(self); self._pt.timeout.connect(self.preview.update); self._pt.start(1000)

    def _open_settings(self):
        Settings(self.dock, self).exec()
        self.sync()

    def _pick_shape(self, key):
        if self._lock:
            return
        self.dock.set_ui(shape=key); self.sync()

    def _pick_theme(self, key):
        if self._lock:
            return
        self.dock.set_ui(theme=key, preset=self.dock.ui('preset')); self.sync()

    def _pick_chatpos(self, key):
        if self._lock:
            return
        self.dock.set_ui(chat_pos=key); self.sync()

    def _pick_bpos(self, key):
        if self._lock:
            return
        self.dock.set_ui(bar_pos=key, bars=True); self.sync()

    def sync(self):
        self._lock = True
        d = self.dock
        names = [n for n, _ in PRESETS]
        self.preset.setCurrentText(d.ui('preset') if d.ui('preset') in names else 'Свой')
        sh = d.ui('shape')
        for k, b in self.shape_btns.items():
            b.setChecked(k == sh)
        th = d.ui('theme')
        for k, b in self.theme_btns.items():
            b.setChecked(k == th)
        cp = d.ui('chat_pos')
        for k, b in self.chatpos_btns.items():
            b.setChecked(k == cp)
        bp = d.ui('bar_pos')
        bars_on = bool(d.ui('bars'))
        for k, b in self.bpos_btns.items():
            b.setChecked(k == bp); b.setEnabled(bars_on)
        bw = int(d.ui('bar_w'))
        self.bw.setValue(bw); self.bw.setEnabled(bars_on); self.bw_val.setText('%d px' % bw)
        for key, c in self.cb.items():
            c.setChecked(bool(d.ui(key)))
        chat_on = bool(d.ui('chat'))
        self.cb['tokens'].setEnabled(chat_on); self.cb['cache'].setEnabled(chat_on)
        for b in self.chatpos_btns.values():
            b.setEnabled(chat_on)
        self._lock = False
        self.preview.refresh_size(); self.preview.update()

    def on_change(self, *_):
        if self._lock:
            return
        v = {k: c.isChecked() for k, c in self.cb.items()}
        v['bar_w'] = self.bw.value()
        self.dock.set_ui(**v); self.sync()

    def on_preset(self, i):
        n = self.preset.itemText(i)
        if n != 'Свой':
            self.dock.apply_preset(n); self.sync()

    def reset(self):
        self.dock.apply_preset('Стандарт'); self.sync()


# ---------- главный блок ----------
class LoginHelp(QWidget):
    """Подсказка рядом с окном входа: что делать, в какой аккаунт войти, что происходит сейчас."""
    def __init__(self, dock, st):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.dock, self.st, self.t0, self.done = dock, dict(st), time.time(), False
        self.setWindowTitle('Вход в Claude для виджета')
        self.setStyleSheet('QWidget{background:#1f2228;color:#eee;font-size:14px} QPushButton{background:#d97757;color:#fff;border:0;border-radius:6px;padding:9px 14px;font-weight:bold}'
                           ' QPushButton#sec{background:#3a3f48}')
        v = QVBoxLayout(self); v.setContentsMargins(18, 16, 18, 16); v.setSpacing(12)
        self.head = QLabel(); self.head.setWordWrap(True); self.head.setTextFormat(Qt.TextFormat.RichText); v.addWidget(self.head)
        self.stat = QLabel(); self.stat.setWordWrap(True); v.addWidget(self.stat)
        h = QHBoxLayout()
        self.b1 = QPushButton('Открыть окно ещё раз'); self.b1.clicked.connect(self.again); h.addWidget(self.b1)
        b2 = QPushButton('Закрыть'); b2.setObjectName('sec'); b2.clicked.connect(self.close); h.addWidget(b2); v.addLayout(h)
        self.setFixedWidth(430)
        self.text()
        self.tm = QTimer(self); self.tm.timeout.connect(lambda: safe_call(self.poll)); self.tm.start(1000)
        g = QApplication.primaryScreen().availableGeometry()
        self.adjustSize(); self.move(min(g.left() + 700, g.right() - 440), g.top() + 80)

    def text(self):
        em = self.st.get('email')
        who = ('аккаунт <b style="color:#ffb38a">%s</b>.<br>Это тот же аккаунт, что открыт у вас в программе Claude.' % html.escape(em)) if em else (
            '<b>тот же аккаунт</b>, что открыт у вас в программе Claude.<br>Какой именно: в программе Claude откройте Settings → Account, там указана почта.')
        self.head.setText('<b style="font-size:17px">Войдите в свой аккаунт Claude</b><br><br>'
                          'Виджет не видит ваши лимиты: в его собственном окне вход не выполнен.<br><br>'
                          '<b>1.</b> Слева откроется окно claude.ai (через несколько секунд).<br><br>'
                          '<b>2.</b> Войдите там в ' + who + '<br><br>'
                          '<b>3.</b> Больше ничего делать не нужно. Окно спрячется само, и цифры появятся.')

    def say(self, t, col='#ffd166'):
        self.stat.setStyleSheet('color:%s;font-weight:bold' % col)
        if self.stat.text() != t:
            self.stat.setText(t); self.adjustSize()

    def again(self):
        w = self.dock.engine.workers.get('claude')
        self.st = dict(getattr(w, 'login_state', None) or self.st)
        self.t0 = time.time(); self.text(); self.dock.login_open(self.st)

    def poll(self):
        if self.done:
            return
        w = self.dock.engine.workers.get('claude'); m = self.dock.engine.mods.get('claude')
        if not w or not m:
            return
        ls = getattr(w, 'login_state', None); dt = time.time() - self.t0
        if ls is None and dt > 5:
            self.done = True
            m.login_flag_clear(); hide_port_windows(self.st['port'])
            self.say('Готово! Вход выполнен, лимиты приходят.', '#5fd38d'); self.b1.hide()
            self.dock.engine.refresh(); QTimer.singleShot(6000, lambda: safe_call(self.close)); return
        wrong = (ls or {}).get('others', {}).get(self.st['port'])
        if wrong is not None and dt > 5:
            need = self.st.get('email') or 'тот, что открыт в программе Claude'
            self.say('Вы вошли в другой аккаунт: %s. Нужен %s. Нажмите «Открыть окно ещё раз» и войдите в него.' % (wrong or 'без названия', need), '#ff7b72')
            return
        if dt < 20:
            self.say('Открываю окно входа…')
        elif not self.dock._login_alive:
            m.login_flag_clear()
            self.say('Окно входа закрыто, вход не выполнен. Нажмите «Открыть окно ещё раз».', '#ff7b72')
        else:
            self.say('Жду, пока вы войдёте…')
            if int(dt) % 60 == 0:
                m.login_flag_set(self.st['profile'])   # окно не прячем, пока человек входит

    def closeEvent(self, e):
        self.tm.stop()
        m = self.dock.engine.mods.get('claude')
        if m and not self.done:
            m.login_flag_clear(); hide_port_windows(self.st['port'])
        self.dock._login_help = None
        super().closeEvent(e)


class Dock(QWidget):
    ORDER = ['claude', 'codex', 'antigravity', 'grok']

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.cfg = load_cfg()
        if 'bars' in self.cfg:   # старая настройка 1.2.3 переезжает в конструктор
            u = dict(self.cfg.get('ui', {})); u.setdefault('bars', bool(self.cfg.pop('bars'))); self.cfg['ui'] = u
        self.bus = Bus(); self.bus.changed.connect(self.relayout); self.bus.procs.connect(self.apply_procs); self.bus.show_req.connect(self.show_now); self.bus.upd.connect(self.finish_auto_update)
        aset_dir = os.path.join(RES, 'assets') if os.path.isdir(os.path.join(RES, 'assets')) else os.path.join(os.path.dirname(RES), 'assets')
        icons = {k: os.path.join(aset_dir, 'icon_%s.png' % k) for k in self.ORDER}
        self.st = {k: AIState(k, t, QPixmap(icons[k]) if os.path.exists(icons[k]) else QPixmap())
                   for k, t in (('claude', 'Claude'), ('codex', 'Codex'), ('antigravity', 'Antigravity'), ('grok', 'Grok'))}
        self.engine = Engine(self.st, self.bus)
        self.rows = []; self.cells = []; self._seps = []; self._force_show = False; self._det = {}; self._alarm = {}; self._dbl = False; self._drag = None; self._moved = False; self._procs = {}; self._user_hidden = False; self._ready = False
        self._win = {}; self._proc_busy = False; self._read_busy = False; self._last_proc_ok = time.time()
        self.t_proc = QTimer(self); self.t_proc.timeout.connect(self.check_procs); self.t_proc.start(3000)
        self.t_codex = QTimer(self); self.t_codex.timeout.connect(self.read_bg); self.t_codex.start(20000)
        self.t_guard = QTimer(self); self.t_guard.timeout.connect(self.guard); self.t_guard.start(15000)   # страж: окно на экране, поверх, данные не зависли
        self.t_tick = QTimer(self); self.t_tick.timeout.connect(self.relayout); self.t_tick.start(30000)
        self.t_blink = QTimer(self); self.t_blink.timeout.connect(self.tick); self.t_blink.start(1000)
        self.t_hide = QTimer(self); self.t_hide.timeout.connect(self.hide_bridges); self.t_hide.start(3000)
        self.t_stat = QTimer(self); self.t_stat.timeout.connect(lambda: [stat(a, 'hourly') for a in self.st.values() if a.running]); self.t_stat.start(3600000)
        self.tray = QSystemTrayIcon(QIcon(icons['claude']), self); self.tray.setToolTip('AIWidgetDock %s' % VERSION)
        self._tm = QMenu(); self._tm_src = None; self._tm.aboutToShow.connect(self._fill_tray)   # меню трея собирается заново при каждом открытии (свежие аккаунты)
        self.tray.setContextMenu(self._tm); self.tray.show(); self.tray.activated.connect(self.on_tray)
        self.tray.messageClicked.connect(lambda: safe_call(self.login_click))   # клик по уведомлению «не получает лимиты»
        self.check_procs(); self.engine.read_all(); self.relayout()
        if self.cfg['x'] >= 0:
            self.move(self.cfg['x'], self.cfg['y'])
        else:
            g = QApplication.primaryScreen().availableGeometry(); self.move(g.right() - self.width() - 20, g.bottom() - self.height() - 70)
        self.ensure_on_screen()
        try:
            QApplication.instance().screenRemoved.connect(lambda *_: QTimer.singleShot(1500, self.ensure_on_screen))
            QApplication.instance().screenAdded.connect(lambda *_: QTimer.singleShot(1500, self.ensure_on_screen))
        except Exception:
            pass
        if self.cfg.get('first_run'):
            self.cfg['first_run'] = False; save_cfg(self.cfg); QTimer.singleShot(800, self.show_readme)
        QTimer.singleShot(15000, lambda: self.check_update(False))
        if getattr(sys, 'frozen', False) and not self.cfg.get('autostart_init'):   # автозапуск с Windows включён по умолчанию
            self.cfg['autostart_init'] = True; save_cfg(self.cfg); self.set_autostart(True)
        if not self.cfg.get('lnk_made'):
            self.cfg['lnk_made'] = True; save_cfg(self.cfg); threading.Thread(target=make_start_shortcut, daemon=True).start()
        self.t_upd = QTimer(self); self.t_upd.timeout.connect(lambda: self.check_update(False)); self.t_upd.start(2 * 3600 * 1000)   # и дальше раз в 2 часа

    def _fill_tray(self):
        try:
            self._tm.clear(); self._tm_src = self.menu()
            for a in self._tm_src.actions():
                self._tm.addAction(a)
        except Exception as ex:
            log('tray menu: %r' % ex)

    def show_now(self):
        """Показать виджет сейчас (из трея, ярлыка или повторного запуска exe), даже без запущенных ИИ."""
        self._user_hidden = False; self._force_show = True
        self.relayout(); self.ensure_on_screen()
        if not self.isVisible():
            self.show()
        self.raise_()

    def should_show(self):
        act = [self.st[x] for x in self.ORDER if self.st[x].running]
        return ((bool(act) and self._active_ai()) or self._force_show or not self.cfg.get('hide_min', False)) and not self._user_hidden

    def ensure_on_screen(self):
        """Если виджет оказался за пределами экранов или заехал за край — вернуть в рабочую область экрана."""
        try:
            fr = self.frameGeometry()
            best_g = None; best_area = 0
            for s in QApplication.screens():
                g = s.availableGeometry()
                if g.intersects(fr):
                    inter = g.intersected(fr)
                    area = inter.width() * inter.height()
                    if area > best_area:
                        best_area = area; best_g = g
            if best_g is None or best_area < min(40, fr.width()) * min(20, fr.height()):
                g = QApplication.primaryScreen().availableGeometry()
                nx = max(g.left(), g.right() - self.width() - 20)
                ny = g.top() + 80
            else:
                g = best_g
                nx = min(max(self.x(), g.left()), max(g.left(), g.right() - self.width() + 1))
                ny = min(max(self.y(), g.top()), max(g.top(), g.bottom() - self.height() + 1))
            if nx != self.x() or ny != self.y():
                self.move(nx, ny)
                self.cfg['x'], self.cfg['y'] = self.x(), self.y(); save_cfg(self.cfg)
                log('moved back on screen: %d,%d' % (self.x(), self.y()))
        except Exception as ex:
            log('on screen: %r' % ex)

    def _keep_topmost(self):
        """Фиксирует HWND_TOPMOST без активации — виджет не прячется после Win+D или потери фокуса."""
        try:
            import ctypes
            ctypes.windll.user32.SetWindowPos(int(self.winId()), -1, 0, 0, 0, 0, 0x0013)
        except Exception:
            pass

    def guard(self):
        """Страж раз в 15 с: виджет на экране и поверх окон; если проверка процессов зависла — сбросить её."""
        try:
            self.engine.watchdog()
        except Exception as e:
            log('watchdog: %r' % e)
        try:
            if self._proc_busy and time.time() - self._last_proc_ok > 60:
                log('guard: process check stuck, reset'); self._proc_busy = False
            if self._read_busy and time.time() - getattr(self, '_read_start', 0) > 120:
                log('guard: data read stuck, reset'); self._read_busy = False
            if self._ready and self.should_show():
                if self.isMinimized():
                    self.showNormal()
                if not self.isVisible():
                    self.show()
                self.ensure_on_screen()
                has_dialog = any(isinstance(w, (QDialog, QMenu)) and w.isVisible() for w in QApplication.topLevelWidgets())
                if not self._drag and not has_dialog:
                    self._keep_topmost()
                    self.raise_()
        except Exception as ex:
            log('guard: %r' % ex)

    def read_bg(self):
        """Чтение журналов Codex / Claude Code в фоне: окно виджета не подвисает на больших файлах."""
        if self._read_busy:
            return
        self._read_busy = True; self._read_start = time.time()

        def run():
            try:
                self.engine.read_all()
            except Exception as ex:
                log('read: %r' % ex)
            finally:
                self._read_busy = False
        threading.Thread(target=run, daemon=True).start()

    def refresh_all(self):
        """Кнопка «Обновить»: перезапуск чтения всех ИИ и браузеров виджета, данные подтягиваются заново."""
        try:
            for k in list(self.engine.workers):
                w = self.engine.workers.get(k)
                if w is not None and hasattr(w, 'isRunning') and not w.isRunning():   # поток движка умер — запускаем заново
                    self.engine.workers.pop(k, None); log('worker %s dead, restart' % k)
                    if self.st[k].running:
                        self.engine.start(k)
            self.engine._web_ts = 0; self.engine._web_busy = False
            for w in self.engine.workers.values():
                try:
                    w.force_refresh = True
                except Exception:
                    pass
            self._read_busy = False; self.read_bg(); self.check_procs()
            self.notify('AIWidgetDock', 'Данные обновляются: цифры подтянутся за 10–30 секунд.')
        except Exception as ex:
            log('refresh: %r' % ex)

    def check_procs(self):
        """Проверка программ ИИ в фоновом потоке (окно виджета не подвисает). Результат приходит в apply_procs."""
        if self._proc_busy:
            return
        self._proc_busy = True

        def run():
            r = {}
            try:
                try:
                    out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'], creationflags=0x08000000, timeout=20).decode('utf-8', 'ignore').lower()
                except Exception:
                    out = ''
                if not out:
                    return   # tasklist не ответил: оставляем прежнее состояние, ничего не прячем
                r = {'claude': window_state(['claude.exe'], out), 'codex': window_state(['codex.exe', 'chatgpt.exe', 'openai.codex.exe'], out),
                     'antigravity': window_state(['antigravity.exe'], out), 'grok': 'open' if proc_running(['grok.exe'], out) else None}
                if not r['grok']:
                    d = os.path.join(os.path.expanduser('~'), '.grok', 'sessions')
                    if os.path.isdir(d):
                        fs = glob.glob(os.path.join(d, '**', '*'), recursive=True)
                        if fs and time.time() - max(os.path.getmtime(x) for x in fs) < 1800:
                            r['grok'] = 'open'
                self.bus.procs.emit(r)
            except Exception as ex:
                log('procs: %r' % ex)
            finally:
                self._proc_busy = False; self._last_proc_ok = time.time()
        threading.Thread(target=run, daemon=True).start()

    def apply_procs(self, r):
        """Строка ИИ есть, пока его программа работает (в том числе в трее). Сам блок виден, пока открыто окно хотя бы одного ИИ:
        все окна ИИ свёрнуты или закрыты в трей — виджет уходит в трей и появится сам, когда окно ИИ откроется снова."""
        try:
            prev = dict(self._win); self._win = dict(r); self._procs = {k: bool(v) for k, v in r.items()}
            ch = False
            for k, a in self.st.items():
                stt = r.get(k)
                if k == 'antigravity' and stt == 'tray':
                    stt = None   # фоновые процессы Antigravity без окон остаются после закрытия программы
                on = bool(stt) and self.cfg['show'].get(k, True)
                if on != a.running:
                    a.running = on; ch = True; stat(a, 'start' if on else 'stop')
                    if on:
                        self.engine.start(k)
                    else:
                        self.engine.stop(k)
                if on and stt == 'open' and prev.get(k) != 'open':   # окно ИИ открыли — виджет показывается снова
                    self._user_hidden = False; self._force_show = False; ch = True
            if ch or self._active_ai() != getattr(self, '_was_active', None):
                self._was_active = self._active_ai(); self.relayout()
        except Exception as ex:
            log('apply procs: %r' % ex)

    def _active_ai(self):
        """Есть ли сейчас открытое (не свёрнутое) окно ИИ. Codex в терминале окон не имеет — считаем по свежему журналу."""
        hide_min = self.cfg.get('hide_min', False)
        for k, a in self.st.items():
            if not a.running:
                continue
            s = self._win.get(k)
            if s == 'open' or (s == 'min' and not hide_min):
                return True
            if k == 'codex' and s == 'tray' and time.time() - max(a.ch_ts or 0, a.ctx_ts or 0, a.updated or 0) < 600:
                return True
        return False

    def fonts(self):
        k = self.cfg['scale'] / 100.0
        f = QFont(self.cfg['font']); f.setPixelSize(max(6, int(self.cfg['size'] * k)))
        f.setBold(self.cfg['bold']); f.setItalic(self.cfg['italic'])
        if self.cfg['upper']:
            f.setCapitalization(QFont.Capitalization.AllUppercase)
        return f, k

    GREY = QColor('#9aa0a6')

    def ttl_for(self, a):
        v = str(self.cfg.get('ttl', {}).get(a.key, 'auto'))
        if v != 'auto':
            try:
                return int(v)
            except ValueError:
                pass
        return (a.ch_ttl or 3600) if a.key == 'claude' else 600

    def chat_info(self, a):
        """Текущий чат: токены, зона, остаток кэша. None — нечего показывать."""
        if not self.cfg.get('chat_line', True):
            return None
        now = time.time()
        if a.ch_used and a.ch_ts and now - a.ch_ts <= 12 * 3600:
            used, ts, appr = a.ch_used, a.ch_ts, a.ch_approx
        elif a.key != 'codex' and a.ctx_used:
            used, ts, appr = a.ctx_used, (a.ctx_ts if (a.ctx_ts and now - a.ctx_ts <= 12 * 3600) else 0.0), False
        else:
            return None
        limit = max(1, int(self.cfg.get('chat_limit', {}).get(a.key, 400))) * 1000
        r = used / float(limit)
        ci = {'used': used, 'limit': limit, 'zone': 0 if r < 0.375 else 1 if r < 0.75 else 2 if r < 0.875 else 3,
              'ts': ts, 'ttl': 0, 'left': None, 'state': None, 'approx': bool(appr and ts)}
        if ts:
            ttl = self.ttl_for(a); left = ts + ttl - now
            ci.update(ttl=ttl, left=left, state='dead' if left <= 0 else 'beep' if left <= min(300, ttl * 0.1) else 'warn' if left <= ttl * 0.25 else 'ok')
        return ci

    def chat_segs(self, ci, cache=True, tokens=True):
        tc = QColor(TOK_ZONES[ci['zone']]); segs = []
        st = ci['state']
        if cache and st == 'dead':
            segs.append(('кэш остыл', QColor('#8a8f98'), False))
        elif cache and st:
            left = ci['left']
            if self.ui('time_short'):
                t = '%dм' % max(1, -(-int(left) // 60)) if left >= 60 else '%dс' % max(1, int(left))
            else:
                t = ('%dм' % -(-int(left) // 60)) if left >= 600 else '%d:%02d' % (int(left) // 60, int(left) % 60)
            if st == 'beep':
                segs.append(('ХОД! ' + t, QColor('#e8203c'), True))
            elif st == 'warn':
                segs.append(('кэш ' + t, QColor('#e8203c'), True))
            else:
                segs.append(('кэш ' + t, QColor('#2fb35a'), False))
        if cache and segs and tokens:
            segs.append(('  ', tc, False))
        if tokens:
            segs.append(('%s%s/%s%s' % ('~' if ci.get('approx') else '', fmt_k(ci['used']), fmt_k(ci['limit']), '!' if ci['zone'] == 3 else ''), tc, ci['zone'] == 3))
        return segs

    def ui(self, k):
        return self.cfg.get('ui', {}).get(k, UI_DEFAULT[k])

    def theme(self):
        return THEMES.get(self.ui('theme'), THEMES['black'])

    def set_ui(self, **kw):
        u = dict(self.cfg.get('ui', {})); u.update(kw)
        if 'preset' not in kw:
            u['preset'] = 'Свой'
        self.cfg['ui'] = u; save_cfg(self.cfg); self.relayout(); self.update()

    def apply_preset(self, name):
        u = dict(UI_DEFAULT); u.update(dict(PRESETS).get(name, {})); u['theme'] = self.ui('theme'); u['preset'] = name
        self.cfg['ui'] = u; save_cfg(self.cfg); self.relayout(); self.update()

    # ---------- нет данных Claude: вход в один клик ----------
    def login_state(self):
        return getattr(self.engine.workers.get('claude'), 'login_state', None)

    def login_open(self, st):
        """Открыть видимое окно входа (в фоне: закрытие скрытого браузера занимает несколько секунд)."""
        m = self.engine.mods.get('claude')

        def run():
            try:
                m.open_login_window(st['port'], st['profile'])
            except Exception as ex:
                log('login open: %r' % ex)
        self._login_alive = True
        threading.Thread(target=run, daemon=True).start()

    def login_click(self):
        """Клик по «Нет данных»: сам решает, перезапустить браузер или открыть вход."""
        st = self.login_state()
        if not st:
            return
        log('login click: %s port %s' % (st['kind'], st['port']))
        if st['kind'] == 'repair':
            if time.time() - getattr(self, '_repair_ts', 0) < 60:
                return
            self._repair_ts = time.time(); self.update()
            self.notify('Claude', 'Перезапускаю связь с claude.ai. Цифры появятся примерно через полминуты.')
            threading.Thread(target=lambda: safe_call(self.engine.workers['claude'].repair), daemon=True).start()
            return
        h = getattr(self, '_login_help', None)
        if h is not None:
            h.show(); h.raise_(); h.activateWindow(); return
        self.login_open(st)
        self._login_help = LoginHelp(self, st); self._login_help.show(); self._login_help.raise_()

    def login_watch(self):
        """Раз в секунду: заметить пропажу данных, один раз предупредить, следить за окном входа."""
        st = self.login_state(); sig = st and (st['kind'], st['port'])
        if sig != getattr(self, '_login_sig', None):
            self._login_sig = sig; self.relayout()
            if st and self.st['claude'].running and time.time() - getattr(self, '_login_note', 0) > 3600:
                self._login_note = time.time()
                self.notify('Claude: виджет не получает лимиты', 'Нажмите на виджет: он сам откроет окно входа и подскажет, что делать.'
                            if st['kind'] == 'login' else 'Нажмите на виджет, и он восстановит связь.')
        h = getattr(self, '_login_help', None)
        if h is not None and not getattr(self, '_la_busy', False):
            self._la_busy = True

            def run(p=h.st['profile'], m=self.engine.mods.get('claude')):
                try:
                    self._login_alive = m.widget_browser_running(p)
                except Exception:
                    pass
                finally:
                    self._la_busy = False
            threading.Thread(target=run, daemon=True).start()

    def cell_model(self, a):
        """Колонки блока ИИ: [[строки лимитов], [строки чата]]. Строка: (цвет, [(текст, цвет, мигает)], инфо чата, процент для линии, вид)."""
        ap = '~' if a.approx else ''
        only = self.ui('bars') and self.ui('bar_pos') == 'only'   # режим «только линии»: цифр нет
        short = self.ui('time_short')
        lim = []
        if a.key == 'claude' and self.login_state():   # данных нет: вместо цифр понятная просьба нажать
            c = QColor('#ffb020')
            two = 'Чиню связь…' if time.time() - getattr(self, '_repair_ts', 0) < 60 else ('Жду вход…' if getattr(self, '_login_help', None) else 'Нажмите сюда')
            return [[(c, [('Нет данных', c, False)], None, None, 'lim'), (c, [(two, c, False)], None, None, 'lim')]]

        def one(pct, extra, cd=None):
            c = zone_color(pct) if pct is not None else self.GREY
            parts = []
            if self.ui('pct'):
                parts.append('%s%d%%' % (ap, round(pct)) if pct is not None else '—')
            if extra:
                parts.append(extra)
            t = '  '.join(parts)
            segs = [(t, c, False)] if (t and not only) else []
            if cd and not only:
                segs.append(('  ' if t else '', c, ('cd', cd)))
            return (c, segs, None, pct, 'lim')
        if self.ui('session'):
            lim.append(one(a.s_pct, '', a.s_reset if (self.ui('time') and a.s_reset) else None))
        if self.ui('week'):
            lim.append(one(a.w_pct, fmt_date(a.w_reset) if (self.ui('date') and a.w_reset) else ''))
        cache_on, tok_on = self.ui('cache'), self.ui('tokens')
        ci = self.chat_info(a) if (self.ui('chat') and (cache_on or tok_on)) else None
        chat = []
        if ci:
            tc = QColor(TOK_ZONES[ci['zone']])
            tokp = min(100.0, 100.0 * ci['used'] / ci['limit']) if tok_on else None
            if self.ui('chat_pos') == 'row':   # старый вид: чат третьей строкой
                chat.append((tc, [] if only else self.chat_segs(ci, cache_on, tok_on), ci, tokp, 'chat'))
            else:                              # чат отдельным блоком справа: сверху токены, снизу обратный отсчёт кэша
                if tok_on:
                    chat.append((tc, [] if only else self.chat_segs(ci, False, True), ci, tokp, 'tok'))
                if cache_on and ci['state']:
                    cs = [] if only else self.chat_segs(ci, True, False)
                    chat.append((cs[0][1] if cs else tc, cs, ci, None, 'cache'))
        if self.ui('chat_pos') == 'row':
            return [lim + chat]
        return [lim, chat] if chat else [lim]

    def beep(self, n=2):
        if not self.cfg.get('sound', True):
            return

        def run():
            try:
                import winsound
                for _ in range(n):
                    winsound.Beep(1000, 170); time.sleep(0.08)
            except Exception:
                pass
        threading.Thread(target=run, daemon=True).start()

    def notify(self, title, msg):
        try:
            self.tray.showMessage(title, msg, QSystemTrayIcon.MessageIcon.Warning, 8000)
        except Exception:
            pass

    def tick(self):
        """Раз в секунду: мигание, отсчёт кэша, настраиваемые сигналы."""
        safe_call(self.login_watch)
        if not any(a.running for a in self.st.values()):
            return
        self.update()
        now = time.time()
        snd_on = self.cfg.get('sound', True)
        cnot_on = self.cfg.get('cache_notify', True)
        xnot_on = self.cfg.get('ctx_notify', True)
        for a in self.st.values():
            if not a.running:
                continue
            ci = self.chat_info(a)
            if not ci:
                continue
            if ci['state'] == 'beep':
                al = self._alarm.setdefault(a.key, {'n': 0, 'ack': False, 'last': 0.0})
                if a.al_ts != ci['ts']:
                    a.al_ts = ci['ts']; al.update(n=0, ack=False, last=0.0)   # новая серия сигналов для нового кэша
                    if cnot_on:
                        self.notify(a.title, 'Кэш скоро остынет — отправьте «.» или любой запрос, чтобы %s не перечитывал чат заново.' % a.title)
                if snd_on and cnot_on and not al['ack'] and al['n'] < 10 and now - al['last'] >= 5:   # до 10 серий писка каждые 5 с, пока не кликнут по виджету
                    al['last'] = now; al['n'] += 1; self.beep()
            if ci['zone'] == 3 and a.al_zone != 3:
                if xnot_on:
                    self.notify(a.title, 'Чат заполнен: %s из %s. Пора переходить в новый чат.' % (fmt_k(ci['used']), fmt_k(ci['limit'])))
                if snd_on and xnot_on:
                    self.beep(1)
            a.al_zone = ci['zone']

    def metrics(self):
        f, k = self.fonts(); fm = QFontMetrics(f)
        ic = int(self.cfg['icon'] * k) if self.ui('icon') else 0
        return f, k, fm, fm.height() + int(2 * k), ic, int(4 * k), int(6 * k), max(4, int(6 * k))

    def compute_layout(self, act):
        """Рассчитать геометрию виджета (или предпросмотра) для списка активных AIState."""
        f, k, fm, lh, ic, pad, gap, dot = self.metrics()
        bars = self.ui('bars'); bpos = self.ui('bar_pos'); bw = max(10, int(self.ui('bar_w') * k)); dot_on = self.ui('dot')
        short = self.ui('time_short')
        dgap = int(12 * k)   # промежуток с вертикальной перегородкой между блоком лимитов и блоком чата
        norm = lambda t: re.sub(r'\d', '8', t)
        def _sw(sg):
            t, _, blk = sg
            if isinstance(blk, tuple) and short:
                return fm.horizontalAdvance(('  ' if t else '') + '88ч')
            return seg_w(fm, f, sg, norm)
        cells = []
        for a in act:
            cols = []
            for rows_in in self.cell_model(a):
                rows = []; tw_max = 0
                for dcol, segs, ci, pct, kind in rows_in:
                    has_bar = bool(bars and pct is not None)
                    if not segs and not has_bar:
                        continue
                    if segs and ci and ci['state'] and kind in ('chat', 'cache') and self.ui('cache'):   # место под самый длинный вариант «ХОД! 8:88»
                        tw = max(fm.horizontalAdvance('ХОД! 8:88'), fm.horizontalAdvance(norm(segs[0][0]))) + sum(_sw(sg) for sg in segs[1:])
                    else:
                        tw = sum(_sw(sg) for sg in segs)
                    if segs and dot_on:
                        tw += dot + int(4 * k)
                    rh = lh + (int(5 * k) if (has_bar and bpos == 'below') else 0)
                    rows.append((dcol, segs, ci, pct, tw, rh)); tw_max = max(tw_max, tw)
                cols.append({'rows': rows, 'tw': tw_max})
            cols = [c for c in cols if c['rows']] or cols[:1]
            cells.append({'a': a, 'cols': cols})
        shape = self.ui('shape')
        nmax = max([len(c['cols']) for c in cells] + [1])
        gtw = [max([c['cols'][j]['tw'] for c in cells if len(c['cols']) > j] + [0]) for j in range(nmax)]
        for c in cells:
            wsum = 0
            for j, col in enumerate(c['cols']):
                tw = gtw[j] if shape == 'stack' else col['tw']   # в столбике линии выровнены по одной колонке
                anyb = bool(bars and any(r[3] is not None for r in col['rows']))
                col['barx_off'] = 0
                if anyb and bpos == 'right':
                    col['barx_off'] = tw + int(6 * k); cw = col['barx_off'] + bw
                elif anyb and bpos == 'only':
                    cw = bw
                elif anyb and bpos == 'below':
                    cw = max(tw, int(30 * k))
                else:
                    cw = tw
                col['cw'] = cw; wsum += cw
            nrows = max([len(col['rows']) for col in c['cols']] + [0])
            c['rhs'] = [max([col['rows'][i][5] for col in c['cols'] if len(col['rows']) > i] + [lh]) for i in range(nrows)]
            c['dgap'] = dgap
            c['w'] = pad + ((ic + gap) if ic else 0) + wsum + (len(c['cols']) - 1) * dgap + pad + int(6 * k)   # запас справа: курсив и жирный шрифт шире расчёта
            c['h'] = max(ic, sum(c['rhs'])) + 2 * pad
        seps = []
        if not cells:
            w, h = fm.horizontalAdvance('ИИ не запущен') + 4 * pad, lh + 2 * pad
        elif shape == 'strip':
            h = max(c['h'] for c in cells); x = 0
            for i, c in enumerate(cells):
                if i:
                    seps.append((x, pad, x, h - pad))
                c['rect'] = QRectF(x, 0, c['w'], h); x += c['w']
            w = x
        elif shape == 'grid':
            groups = [cells[i:i + 2] for i in range(0, len(cells), 2)]
            colw = [max([g[j]['w'] for g in groups if len(g) > j] + [0]) for j in range(2)]
            y = 0
            for gi, g in enumerate(groups):
                rh = max(c['h'] for c in g)
                if gi:
                    seps.append((pad, y, sum(colw[:len(groups[0])]) - pad, y))
                x = 0
                for j, c in enumerate(g):
                    c['rect'] = QRectF(x, y, colw[j], rh); x += colw[j]
                y += rh
            w, h = sum(colw[:min(2, len(cells))]), y
            if len(cells) > 1:
                seps.append((colw[0], pad, colw[0], h - pad))
        else:
            w = max(c['w'] for c in cells); y = 0
            for i, c in enumerate(cells):
                if i:
                    seps.append((pad, y, w - pad, y))
                c['rect'] = QRectF(0, y, w, c['h']); y += c['h']
            h = y
        return w, h, cells, seps

    def relayout(self):
        act = [self.st[x] for x in self.ORDER if self.st[x].running]
        w, h, cells, seps = self.compute_layout(act)
        self.cells = cells; self._seps = seps
        self.rows = [(c['a'], c['rect']) for c in cells]
        self.setFixedSize(int(w), int(h)); self.update()
        for d in list(self._det.values()):   # открытые подробности обновляются вместе с данными (только если что-то изменилось)
            safe_call(d.build)
        if self._ready:
            want = self.should_show()
            if want and not self.isVisible():
                self.show(); self.ensure_on_screen(); self.raise_(); self._keep_topmost()
            elif not want and self.isVisible():
                self.hide()
            if want != getattr(self, '_last_want', None):
                self._last_want = want; log('widget %s (ai: %s)' % ('shown' if want else 'to tray', ','.join(k for k, v in self._win.items() if v) or '-'))

    def draw_bar(self, p, bx, by, wd, pct, col, thk, th, bg):
        fl = wd * max(0.0, min(100.0, pct)) / 100.0
        sl = Qt.PenStyle.SolidLine; cap = Qt.PenCapStyle.RoundCap
        if bg == 'none':
            p.setPen(QPen(QColor(0, 0, 0, 200), thk + 2, sl, cap)); p.drawLine(QPointF(bx, by), QPointF(bx + wd, by))
        p.setPen(QPen(QColor(*th['track']), thk, sl, cap)); p.drawLine(QPointF(bx, by), QPointF(bx + wd, by))
        if fl >= 1:
            p.setPen(QPen(col, thk, sl, cap)); p.drawLine(QPointF(bx, by), QPointF(bx + fl, by))

    def paint_cell(self, p, c, f, k, fm, lh, ic, pad, gap, dot, th, blink_on, bg):
        a = c['a']; rc = c['rect']; x0 = rc.x() + pad
        adj = (lambda col: QColor(col).darker(135)) if th.get('darken') else (lambda col: QColor(col))
        if ic:
            if not a.icon.isNull():
                src = a.icon
                if th.get('darken') and a.key == 'codex':   # белый значок Codex на светлой теме: инвертируем в тёмный
                    if not hasattr(self, '_icon_inv'):
                        im = a.icon.toImage(); im.invertPixels(); self._icon_inv = QPixmap.fromImage(im)
                    src = self._icon_inv
                p.drawPixmap(int(x0), int(rc.y() + (rc.height() - ic) / 2), src.scaled(ic, ic, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            x0 += ic + gap
        bars = self.ui('bars'); bpos = self.ui('bar_pos'); bw = max(10, int(self.ui('bar_w') * k)); dot_on = self.ui('dot'); short = self.ui('time_short')
        rhs = c['rhs']; top = rc.y() + (rc.height() - sum(rhs)) / 2
        ys = [top + sum(rhs[:i]) for i in range(len(rhs))]
        cx = x0
        for j, col in enumerate(c['cols']):
            if j:   # вертикальная перегородка между блоком лимитов и блоком чата
                sx = cx - c['dgap'] / 2.0
                if bg != 'none':
                    p.setPen(QPen(QColor(*th['sep']), 1)); p.drawLine(int(sx), int(rc.y() + pad), int(sx), int(rc.y() + rc.height() - pad))
            for i, (dcol, segs, ci, pct, tw, rh) in enumerate(col['rows']):
                ry = ys[i]; tx = cx
                if segs and dot_on:
                    p.setPen(Qt.PenStyle.NoPen); p.setBrush(adj(dcol)); p.drawEllipse(QRectF(tx, ry + (lh - dot) / 2, dot, dot)); tx += dot + int(4 * k)
                base = ry + (lh + fm.ascent() - fm.descent()) / 2
                for txt, tcol, blk in segs:
                    cc = adj(tcol)
                    if isinstance(blk, tuple):   # 1.3.7: живой отсчёт до сброса, секунды мелко (или коротко 4ч)
                        if short:
                            mt = txt + fmt_short(blk[1])
                            p.setPen(cc); p.drawText(int(tx), int(base), mt); tx += fm.horizontalAdvance(mt)
                            continue
                        mn, sc = cd_parts(blk[1])
                        mt = txt + mn + ' '
                        p.setPen(cc); p.drawText(int(tx), int(base), mt); tx += fm.horizontalAdvance(mt)
                        if sc:
                            sf = small_font(f); p.setFont(sf); p.setPen(cc)
                            p.drawText(int(tx), int(base), sc); tx += QFontMetrics(sf).horizontalAdvance(sc); p.setFont(f)
                        continue
                    if blk is True and not blink_on:
                        cc.setAlpha(70)
                    if bg == 'none':   # без фона — тёмный контур, чтобы цифры читались на любых обоях
                        path = QPainterPath(); path.addText(tx, base, f, txt)
                        p.setPen(QPen(QColor(0, 0, 0, 220 if cc.alpha() > 100 else 60), max(2.0, 2.5 * k))); p.setBrush(Qt.BrushStyle.NoBrush); p.drawPath(path)
                        p.setPen(Qt.PenStyle.NoPen); p.setBrush(cc); p.drawPath(path)
                    else:
                        p.setPen(cc); p.drawText(int(tx), int(base), txt)
                    tx += fm.horizontalAdvance(txt)
                if bars and pct is not None:
                    thk = max(2.0, 2.0 * k); by = ry + lh / 2.0
                    if bpos == 'right':
                        bx, wd = cx + col['barx_off'], bw
                    elif bpos == 'below':
                        bx, wd, by = cx, col['cw'], ry + lh + int(2 * k) + thk / 2
                    else:
                        bx, wd = cx, bw
                    self.draw_bar(p, bx, by, wd, pct, adj(dcol), thk, th, bg)
            cx += col['cw'] + c['dgap']

    def draw_widget_body(self, p, w, h, cells, seps, blink_on=True, catch_mouse=False):
        f, k, fm, lh, ic, pad, gap, dot = self.metrics(); p.setFont(f)
        th = self.theme()
        bg = self.cfg['bg']
        if bg != 'none':
            al = 235 if bg == 'black' else int(255 * self.cfg['bg_alpha'] / 100)
            path = QPainterPath(); path.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 5 * k, 5 * k)
            p.fillPath(path, QColor(th['bg'][0], th['bg'][1], th['bg'][2], al)); p.setPen(QPen(QColor(th['border'][0], th['border'][1], th['border'][2], al), 1)); p.drawPath(path)
        elif catch_mouse:
            p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, 1))
        if not cells:
            p.setPen(QColor(th['grey'])); p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, 'ИИ не запущен'); return
        if bg != 'none':
            p.setPen(QPen(QColor(*th['sep']), 1))
            for x1, y1, x2, y2 in seps:
                p.drawLine(int(x1), int(y1), int(x2), int(y2))
        for c in cells:
            self.paint_cell(p, c, f, k, fm, lh, ic, pad, gap, dot, th, blink_on, bg)

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        self.draw_widget_body(p, self.width(), self.height(), getattr(self, 'cells', []), getattr(self, '_seps', []), int(time.time()) % 2 == 0, catch_mouse=True)

    def mousePressEvent(self, e):
        for al in self._alarm.values():   # клик по виджету гасит писк «ХОД!»
            al['ack'] = True
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft(); self._moved = False

    def mouseMoveEvent(self, e):
        if self._drag is not None and not self.cfg.get('locked', False) and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag); self._moved = True

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            if self._dbl:   # второй «отпуск» после двойного клика — не открывать заново
                self._dbl = False; self._drag = None; return
            if self._moved:
                self.cfg['x'], self.cfg['y'] = self.x(), self.y(); save_cfg(self.cfg)
            else:
                pos = e.position()
                for a, rc in self.rows:
                    if rc.contains(pos):
                        if a.key == 'claude' and self.login_state():
                            self.login_click(); break
                        self.open_details(a); break
            self._drag = None
        elif e.button() == Qt.MouseButton.RightButton:
            self.menu().exec(e.globalPosition().toPoint())

    def mouseDoubleClickEvent(self, e):   # двойной клик по блоку: первый клик уже открыл подробности, второй ничего не меняет
        self._dbl = True

    def close_details(self):
        for d in list(self._det.values()):
            safe_call(d.close)
        self._det.clear()

    def open_details(self, a):
        same = a.key in self._det
        self.close_details()
        if same:   # повторный клик по той же строке — свернуть
            return
        d = Details(self, a); d.adjustSize(); self._det[a.key] = d
        if not self.cfg.get('details_pin', True):
            QTimer.singleShot(8000, lambda w=d: safe_call(w.close))
        g = QApplication.primaryScreen().availableGeometry()
        x = min(self.x(), g.right() - d.width()); y = self.y() - d.height() - 6
        if y < g.top():
            y = self.y() + self.height() + 6
        d.move(x, y); d.show()

    def menu(self):
        m = QMenu(self)
        m.addAction('Показать виджет', self.show_now)
        m.addAction('Обновить данные (если цифры не подтянулись)', self.refresh_all)
        m.addSeparator()
        m.addAction('Настройки…', lambda: Settings(self).exec())
        hm = m.addAction('Прятать в трей, когда окна ИИ свёрнуты'); hm.setCheckable(True); hm.setChecked(self.cfg.get('hide_min', False))
        hm.toggled.connect(lambda on: (self.cfg.__setitem__('hide_min', bool(on)), save_cfg(self.cfg), self.relayout()))
        p = m.addAction('Подробности: держать открытыми'); p.setCheckable(True); p.setChecked(self.cfg.get('details_pin', True))
        p.toggled.connect(lambda on: (self.cfg.__setitem__('details_pin', bool(on)), save_cfg(self.cfg)))
        m.addAction('Закрыть подробности', self.close_details)
        m.addAction('Конструктор вида…', lambda: Builder(self).exec())
        bz = m.addAction('Линии-индикаторы'); bz.setCheckable(True); bz.setChecked(self.ui('bars'))
        bz.toggled.connect(lambda on: self.set_ui(bars=bool(on)))
        m.addSeparator()
        wk = self.engine.workers.get('claude'); sess = getattr(self.engine, 'sessions', [])
        if wk and sess:   # какой аккаунт Claude показывать (как в старом виджете)
            sm = m.addMenu('Выбрать аккаунт Claude')
            sel = getattr(wk, 'selected_session_key', None)
            sm.addAction(('● ' if not sel else '') + 'Авто — как в Claude Desktop', lambda checked=False: wk.select_session(None))
            sm.addSeparator()
            for s in sess:
                sm.addAction(('● ' if s.get('session_key') == sel else '') + '%s (%s)' % (s.get('email') or 'Неизвестный', s.get('source_name') or 'Куки'),
                             lambda checked=False, k=s.get('session_key'): wk.select_session(k))
        am = m.addMenu('Аккаунты: подключить / переключить')
        try:
            cm = self.engine.mods.get('claude')
            profs = cm.load_cdp_profiles() if cm else []
        except Exception:
            profs = []
        for i, pr in enumerate(profs, 1):
            am.addAction('Claude: аккаунт %d — открыть вход в браузере' % i, lambda checked=False, p=pr: self.acc_claude_open(p))
        am.addAction('Claude: добавить ещё один аккаунт', self.acc_claude_add)
        am.addSeparator()
        am.addAction('Codex и Antigravity: как сменить аккаунт', self.acc_help)
        lk = m.addAction('Закрепить положение'); lk.setCheckable(True); lk.setChecked(self.cfg.get('locked', False))
        lk.toggled.connect(lambda on: (self.cfg.__setitem__('locked', bool(on)), save_cfg(self.cfg)))
        a = m.addAction('Запускать с Windows'); a.setCheckable(True); a.setChecked(self.autostart_on()); a.toggled.connect(self.set_autostart)
        m.addAction('Проверить обновление', lambda: self.check_update(True))
        m.addAction('Откатиться на другую версию…', self.rollback)
        au = m.addAction('Автообновление'); au.setCheckable(True); au.setChecked(not self.cfg.get('no_auto_update', False))
        au.toggled.connect(lambda on: (self.cfg.__setitem__('no_auto_update', not on), save_cfg(self.cfg)))
        m.addAction('Инструкция (ReadMe)', self.show_readme)
        m.addAction('Папка настроек и статистики', lambda: os.startfile(DATA))
        m.addSeparator()
        m.addAction('Версия ' + VERSION).setEnabled(False)
        m.addAction('Свернуть в трей (вернётся сам, когда откроете окно ИИ)', self.minimize_to_tray)
        m.addAction('Закрыть полностью', self.quit_full)
        return m

    def acc_claude_open(self, pr):
        """Открыть видимое окно браузера виджета, чтобы войти в нужный аккаунт claude.ai."""
        try:
            self.login_open(pr)   # 1.3.11: раньше вкладка открывалась в скрытом окне, и его не было видно
            self.notify('AIWidgetDock', 'Через несколько секунд откроется окно claude.ai. Войдите и закройте его: виджет подхватит аккаунт сам.')
        except Exception as ex:
            log('acc open: %r' % ex); self.notify('AIWidgetDock', 'Не удалось открыть браузер: %s' % ex)

    def acc_claude_add(self):
        """Добавить ещё один браузер виджета (отдельный профиль) для второго аккаунта Claude."""
        try:
            cm = self.engine.mods['claude']
            lst = cm.load_cdp_profiles()
            port = max([x['port'] for x in lst] + [9230]) + 1
            while port in (9223, 9224, 9225, 9226):   # эти порты занимают чужие браузеры
                port += 1
            prof = 'ClaudeWidget%d' % (len(lst) + 1)
            while any(x['profile'] == prof for x in lst):
                prof += 'x'
            lst.append({'port': port, 'profile': prof}); cm.save_cdp_profiles(lst)
            cm.launch_cdp_chrome(port, prof, visible=True)
            self.notify('AIWidgetDock', 'Новый аккаунт: войдите в claude.ai в открывшемся окне, потом закройте его.')
            QTimer.singleShot(20000, self.engine.refresh)
        except Exception as ex:
            log('acc add: %r' % ex); self.notify('AIWidgetDock', 'Не удалось добавить аккаунт: %s' % ex)

    def acc_help(self):
        QMessageBox.information(self, APP,
            'Виджет читает тот аккаунт, в который вошла сама программа.\n\n'
            'Codex: выйдите в приложении Codex и войдите другим аккаунтом, затем сделайте один запрос. '
            'Виджет подхватит новые лимиты сам.\n\n'
            'Antigravity: войдите в нужный аккаунт Google в самой программе. '
            'Если данных нет, закройте и откройте Antigravity.\n\n'
            'Claude: пункты выше в этом меню открывают отдельное окно браузера для входа в claude.ai.')

    def hide_bridges(self):
        try:
            m = self.engine.mods.get('claude')
            ports = {int(p['port']) for p in m.load_cdp_profiles()} if m else {9222, 9230}
            hide_bridge_windows(ports)
        except Exception as ex:
            log('hide bridges: %r' % ex)

    def minimize_to_tray(self):
        self._user_hidden = True; self._force_show = False; self.hide(); log('user: minimize to tray')
        self.notify('AIWidgetDock', 'Виджет в трее (значок у часов). Появится сам, когда откроете окно ИИ, или по клику на значок.')

    def on_tray(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_now()   # показать даже без запущенных ИИ

    def closeEvent(self, e):
        """Alt+F4 и подобное не закрывают виджет: он уходит в трей."""
        if getattr(self, '_quitting', False):
            e.accept(); return
        e.ignore(); self.minimize_to_tray()

    def quit_full(self):
        if QMessageBox.question(self, APP, 'Закрыть виджет полностью?\nОн снова запустится при входе в Windows, ярлыком на рабочем столе или из меню «Пуск».') == QMessageBox.StandardButton.Yes:
            self._quitting = True; log('user: quit'); QApplication.quit()

    def show_readme(self):
        d = QDialog(self); d.setWindowTitle('AIWidgetDock — инструкция'); d.resize(560, 560)
        v = QVBoxLayout(d); t = QTextBrowser(); t.setHtml(README); v.addWidget(t)
        b = QPushButton('Понятно'); b.clicked.connect(d.accept); v.addWidget(b); d.exec()

    RUNKEY = r'Software\Microsoft\Windows\CurrentVersion\Run'

    def autostart_on(self):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.RUNKEY) as k:
                winreg.QueryValueEx(k, APP); return True
        except Exception:
            return False

    def set_autostart(self, on):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.RUNKEY, 0, winreg.KEY_SET_VALUE) as k:
                if on:
                    winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, '"%s"' % sys.executable)
                else:
                    winreg.DeleteValue(k, APP)
            if self.cfg.get('autostart_off') != (not on):   # выключил сам пользователь — сторож автозапуск не возвращает
                self.cfg['autostart_off'] = not on; save_cfg(self.cfg)
        except Exception as e:
            log('autostart: %r' % e)

    def self_heal(self):
        """Автозапуск и ярлык в «Пуске» всегда ведут на тот exe, который реально запущен (после переноса, отката, обновления)."""
        if not getattr(sys, 'frozen', False):
            return
        try:
            import winreg
            cur = None
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.RUNKEY) as k:
                    cur = winreg.QueryValueEx(k, APP)[0]
            except Exception:
                pass
            if cur is not None and cur != '"%s"' % sys.executable:
                self.set_autostart(True); log('autostart path fixed: %s -> %s' % (cur, sys.executable))
            elif cur is None and not self.cfg.get('autostart_off'):
                self.set_autostart(True); log('autostart restored')
            # ярлыки «AIWidgetDock» в меню «Пуск» и на рабочем столе всегда ведут на запущенный exe (создаются, если их нет)
            make_shortcut(os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'AIWidgetDock.lnk'), sys.executable)
            make_shortcut(os.path.join(desktop_dir(), 'AIWidgetDock.lnk'), sys.executable)
        except Exception as ex:
            log('self heal: %r' % ex)

    def show_whatsnew(self):
        """После обновления — уведомление у часов: версия и что нового."""
        f = os.path.join(DATA, 'whatsnew.json')
        try:
            if not os.path.exists(f):
                return
            w = json.load(open(f, encoding='utf-8')); os.remove(f)
            if w.get('tag') == VERSION:
                notes = re.sub(r'[#*`]', '', w.get('notes') or '').strip()
                self.tray.showMessage('AIWidgetDock обновлён до %s' % VERSION, notes[:240] or 'Улучшена работа виджета.', QSystemTrayIcon.MessageIcon.Information, 12000)
                log('updated to %s' % VERSION)
        except Exception as ex:
            log('whatsnew: %r' % ex)

    def check_failed_update(self):
        """Если прошлая установка не запустилась и bat вернул прежнюю версию, сообщить об этом."""
        f = os.path.join(DATA, 'update_failed.txt')
        try:
            if not os.path.exists(f):
                return
            tag = open(f, encoding='utf-8').read().strip() or '?'
            os.remove(f)
        except Exception:
            return
        rec = ''
        try:   # рекомендуем последнюю выпущенную версию
            req = urllib.request.Request('https://api.github.com/repos/%s/releases/latest' % REPO, headers={'User-Agent': APP})
            lt = str(json.load(urllib.request.urlopen(req, timeout=5)).get('tag_name', '')).lstrip('vV')
            if lt and lt != tag:
                rec = '\nРекомендуем попробовать последнюю версию: %s.' % lt
        except Exception:
            pass
        if QMessageBox.question(self, APP, 'Версия %s не запустилась, поэтому возвращена версия %s. Всё работает как раньше.%s\n\n'
                                'Открыть список версий, чтобы выбрать другую?' % (tag, VERSION, rec)) == QMessageBox.StandardButton.Yes:
            self.rollback()

    def _save_whatsnew(self, tag, notes):
        try:
            with open(os.path.join(DATA, 'whatsnew.json'), 'w', encoding='utf-8') as f:
                json.dump({'tag': tag, 'notes': notes}, f, ensure_ascii=False)
        except Exception:
            pass

    def finish_auto_update(self, d):
        """Скачанное в фоне обновление ставится, когда пользователь не работает с окнами виджета."""
        if self._drag or any(isinstance(w, QDialog) and w.isVisible() for w in QApplication.topLevelWidgets()):
            QTimer.singleShot(60000, lambda: self.finish_auto_update(d)); return
        try:
            self._save_whatsnew(d['tag'], d['notes']); log('auto update %s -> %s' % (VERSION, d['tag']))
            self.tray.showMessage('AIWidgetDock', 'Устанавливается обновление %s. Виджет перезапустится сам.' % d['tag'], QSystemTrayIcon.MessageIcon.Information, 5000)
            QTimer.singleShot(1500, lambda: self._install_exe(None, d['tag'], d['new']))
        except Exception as ex:
            log('auto update install: %r' % ex)

    def _install_exe(self, url, tag='', new=None):
        """Скачать exe и заменить запущенный файл безопасно: прежняя версия сохраняется в AppData\\AIWidgetDock\\prev."""
        if new is None:
            new = os.path.join(tempfile.gettempdir(), 'AIWidgetDock_new.exe')
            urllib.request.urlretrieve(url, new)
        exe = sys.executable
        prevdir = os.path.join(DATA, 'prev'); os.makedirs(prevdir, exist_ok=True)
        prev = os.path.join(prevdir, 'AIWidgetDock_prev.exe')
        shutil.copy2(exe, prev)
        flag = os.path.join(DATA, 'started.flag'); target = os.path.join(DATA, 'update_target.txt'); failed = os.path.join(DATA, 'update_failed.txt')
        with open(target, 'w', encoding='utf-8') as f:
            f.write(tag or '?')
        ver = lambda x: tuple(int(p) for p in x.split('.') if p.isdigit())
        text = update_bat_text(new, exe, flag, target, os.path.basename(exe), prev, failed, bool(tag) and ver(tag) >= (1, 3, 0))
        bat = os.path.join(tempfile.gettempdir(), 'aiwd_update.bat')
        with open(bat, 'w', encoding='utf-8') as f:
            f.write(text)
        # новый exe не должен наследовать переменные PyInstaller старого (иначе «Failed to load Python DLL»)
        env = {k: v for k, v in os.environ.items() if not (k.startswith('_PYI') or k == '_MEIPASS2')}
        env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
        subprocess.Popen(['cmd', '/c', bat], creationflags=0x08000000, env=env); QApplication.quit()

    def rollback(self):
        """Установить любую из прошлых версий из GitHub Releases."""
        if not getattr(sys, 'frozen', False):
            QMessageBox.information(self, APP, 'Откат работает только в собранной программе (exe).'); return
        try:
            req = urllib.request.Request('https://api.github.com/repos/%s/releases?per_page=40' % REPO, headers={'User-Agent': APP})
            rels = json.load(urllib.request.urlopen(req, timeout=10))
        except Exception as e:
            QMessageBox.warning(self, APP, 'Не удалось получить список версий: %s' % e); return
        items = []
        for r in rels:
            if r.get('draft') or r.get('prerelease'):
                continue
            asset = next((x for x in r.get('assets', []) if x.get('name', '').lower().endswith('.exe')), None)
            if asset:
                d = (r.get('published_at') or '')[:10]
                items.append((str(r.get('tag_name', '')).lstrip('vV'), (d[8:10] + '.' + d[5:7] + '.' + d[0:4]) if d else '', r, asset))
        if not items:
            QMessageBox.information(self, APP, 'В релизах нет доступных версий.'); return
        labels = ['%s  (%s)%s' % (t, d, '  — у вас сейчас' if t == VERSION else '') for t, d, _, _ in items]
        lab, ok = QInputDialog.getItem(self, APP, 'Версия, на которую перейти:', labels, 0, False)
        if not ok:
            return
        t, d, r, asset = items[labels.index(lab)]
        if t == VERSION:
            QMessageBox.information(self, APP, 'Эта версия уже установлена.'); return
        notes = (r.get('body') or '').strip()[:600] or '—'
        ver = lambda x: tuple(int(p) for p in x.split('.') if p.isdigit())
        extra = ('\n\nВнимание: версии до 1.2.1 сами обновляются вперёд с ошибкой «Failed to load Python DLL». Если после такого обновления виджет пропал, '
                 'просто запустите его заново ярлыком AIWidgetDock из меню «Пуск». Если версия не запустится сразу, прежняя вернётся сама.') if ver(t) < (1, 2, 1) else ''
        if QMessageBox.question(self, APP, 'Установить версию %s?\n\nЧто в ней:\n%s\n\nВиджет перезапустится. Настройки сохранятся. Автообновление при этом выключится, чтобы виджет не вернулся на новую версию сам (включается в меню «Автообновление»).%s' % (t, notes, extra)) != QMessageBox.StandardButton.Yes:
            return
        self.cfg['no_auto_update'] = (t != items[0][0]); save_cfg(self.cfg)
        try:
            self._install_exe(asset['browser_download_url'], t)
        except Exception as e:
            log('rollback: %r' % e); QMessageBox.warning(self, APP, 'Не удалось установить версию: %s' % e)

    def check_update(self, manual):
        """Обновление с GitHub Releases: новая версия с номером и «что нового».
        Автопроверка (раз в 2 часа) идёт в фоне: скачивает exe и ставит сам, без вопросов; ручная — спрашивает."""
        if not manual:
            if self.cfg.get('no_auto_update') or getattr(self, '_upd_busy', False) or not getattr(sys, 'frozen', False):
                return
            self._upd_busy = True

            def run():
                try:
                    req = urllib.request.Request('https://api.github.com/repos/%s/releases/latest' % REPO, headers={'User-Agent': APP})
                    r = json.load(urllib.request.urlopen(req, timeout=15))
                    tag = str(r.get('tag_name', '')).lstrip('vV')
                    ver = lambda s: tuple(int(x) for x in s.split('.') if x.isdigit())
                    if not tag or ver(tag) <= ver(VERSION):
                        return
                    asset = next((x for x in r.get('assets', []) if x.get('name', '').lower().endswith('.exe')), None)
                    if not asset:
                        return
                    new = os.path.join(tempfile.gettempdir(), 'AIWidgetDock_new.exe')
                    urllib.request.urlretrieve(asset['browser_download_url'], new)
                    if os.path.getsize(new) < 5_000_000 or (asset.get('size') and os.path.getsize(new) != asset['size']):
                        log('auto update: bad download %d' % os.path.getsize(new)); return
                    self.bus.upd.emit({'tag': tag, 'notes': (r.get('body') or '').strip(), 'new': new})
                except Exception as ex:
                    log('auto update: %r' % ex)
                finally:
                    self._upd_busy = False
            threading.Thread(target=run, daemon=True).start()
            return
        try:
            req = urllib.request.Request('https://api.github.com/repos/%s/releases/latest' % REPO, headers={'User-Agent': APP})
            r = json.load(urllib.request.urlopen(req, timeout=10))
            tag = str(r.get('tag_name', '')).lstrip('vV')
            ver = lambda s: tuple(int(x) for x in s.split('.') if x.isdigit())
            if not manual and getattr(self, '_declined', None) == tag:
                return
            if not tag or ver(tag) <= ver(VERSION):
                if manual:
                    QMessageBox.information(self, APP, 'У вас последняя версия %s.' % VERSION)
                return
            notes = (r.get('body') or '').strip() or '—'
            asset = next((x for x in r.get('assets', []) if x.get('name', '').lower().endswith('.exe')), None)
            if manual:
                msg = ('Доступна новая версия %s (у вас %s).\n\nЧто нового:\n%s\n\nОбновить сейчас?' % (tag, VERSION, notes))
                if QMessageBox.question(self, APP, msg) != QMessageBox.StandardButton.Yes:
                    self._declined = tag
                    return
            if not asset or not getattr(sys, 'frozen', False):
                if manual:
                    QMessageBox.information(self, APP, 'Скачайте новую версию со страницы:\n' + r.get('html_url', ''))
                return
            self.cfg['no_auto_update'] = False; save_cfg(self.cfg)
            self._save_whatsnew(tag, notes); log('update %s -> %s' % (VERSION, tag))
            self._install_exe(asset['browser_download_url'], tag)
        except Exception as e:
            log('update: %r' % e)
            if manual:
                QMessageBox.warning(self, APP, 'Не удалось проверить обновление: %s' % e)


_CRASH_FILE = None
_EX_COUNT = [0]


def safe_call(fn, *args):
    """Вызов, который не роняет программу, если окно уже закрыто и удалено (RuntimeError: wrapped C/C++ object has been deleted)."""
    try:
        fn(*args)
    except RuntimeError:
        pass
    except Exception as ex:
        log('safe_call: %r' % ex)


def install_crash_guards():
    """PyQt6 при необработанной ошибке Python в обработчике событий вызывает qFatal() и закрывает программу
    (в Windows это «ошибка в Qt6Core.dll», код 0xc0000409). Свой excepthook отменяет это: ошибка пишется в журнал,
    программа продолжает работать. faulthandler пишет стек в crash.log, если авария всё же случилась."""
    import traceback
    import faulthandler

    def hook(tp, ex, tb):
        try:
            _EX_COUNT[0] += 1
            if _EX_COUNT[0] <= 200:   # чтобы повторяющаяся ошибка не раздувала журнал
                log('UNHANDLED ' + ''.join(traceback.format_exception(tp, ex, tb))[-1800:])
        except Exception:
            pass
    sys.excepthook = hook
    threading.excepthook = lambda a: hook(a.exc_type, a.exc_value, a.exc_traceback)
    try:
        global _CRASH_FILE
        _CRASH_FILE = open(os.path.join(DATA, 'crash.log'), 'a', encoding='utf-8')
        faulthandler.enable(_CRASH_FILE)
    except Exception:
        pass


IPC_NAME = 'AIWidgetDock_ipc_' + re.sub(r'\W', '_', os.environ.get('USERNAME', 'u'))


def _ask_running_to_show(cmd=b'show'):
    """Если виджет уже работает — попросить его показаться (вместо молчаливого выхода, как было до 1.3.4).
    cmd=b'quit' — попросить закрыться: запускают другой (новый) exe, он займёт место старого."""
    from PyQt6.QtNetwork import QLocalSocket
    s = QLocalSocket(); s.connectToServer(IPC_NAME)
    if s.waitForConnected(1500):
        s.write(cmd); s.flush(); s.waitForBytesWritten(1000); s.disconnectFromServer()
        return True
    return False


def _is_new_build():
    """Запущен exe не из постоянной папки и он отличается от установленного (другая версия)."""
    if not getattr(sys, 'frozen', False) or '--here' in sys.argv:
        return False
    if os.path.normcase(os.path.abspath(sys.executable)) == os.path.normcase(INSTALL_EXE):
        return False
    try:
        if not os.path.exists(INSTALL_EXE) or os.path.getsize(INSTALL_EXE) != os.path.getsize(sys.executable):
            return True
        import hashlib
        hs = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
        return hs(INSTALL_EXE) != hs(sys.executable)
    except Exception:
        return True


def _kill_old_instances():
    """Старые версии (до 1.3.4) не умеют показываться по просьбе. Если такая висит невидимой — закрыть её."""
    import ctypes
    from ctypes import wintypes
    me = os.getpid()
    try:
        out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'], creationflags=0x08000000, timeout=20).decode('utf-8', 'ignore')
    except Exception:
        out = ''
    k32 = ctypes.windll.kernel32
    for ln in out.splitlines():
        p = ln.split('","')
        if len(p) < 2 or not p[0].strip('"').lower().startswith('aiwidgetdock'):
            continue
        try:
            pid = int(p[1].strip('"'))
        except ValueError:
            continue
        if pid in (me, os.getppid()):   # собранный exe — это два процесса: загрузчик (родитель) и сама программа
            continue
        path = ''
        hp = k32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if hp:
            buf = ctypes.create_unicode_buffer(1024); n = wintypes.DWORD(1024)
            if k32.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(n)):
                path = buf.value
            k32.CloseHandle(hp)
        if '\\programs\\aiwidgetdock\\' in path.lower():   # чужую старую программу 1.0.0 (установщик PC Organazer) не трогаем
            continue
        if path and os.path.normcase(path) == os.path.normcase(sys.executable):   # свой же файл (загрузчик) — не трогаем
            continue
        subprocess.run(['taskkill', '/F', '/PID', str(pid)], creationflags=0x08000000, timeout=15)
        log('killed old instance %d %s' % (pid, path))


def _relocate():
    """Собранная программа живёт в одной постоянной папке (%LOCALAPPDATA%\\Programs\\AIWidgetDock_Widget).
    Запуск exe из любого другого места (загрузки, флешка, папка с версиями) копирует его туда и запускает оттуда.
    Так автозапуск, ярлыки и обновления всегда ведут на один файл, и виджет не теряется."""
    if not getattr(sys, 'frozen', False) or '--here' in sys.argv:
        return False
    if os.path.normcase(os.path.abspath(sys.executable)) == os.path.normcase(INSTALL_EXE):
        return False
    try:
        os.makedirs(INSTALL_DIR, exist_ok=True)
        for i in range(10):
            try:
                shutil.copy2(sys.executable, INSTALL_EXE); break
            except PermissionError:
                time.sleep(1)
        env = {k: v for k, v in os.environ.items() if not (k.startswith('_PYI') or k == '_MEIPASS2')}
        env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
        subprocess.Popen([INSTALL_EXE], cwd=INSTALL_DIR, env=env, creationflags=0x00000008)   # DETACHED_PROCESS
        log('relocated %s -> %s' % (sys.executable, INSTALL_EXE))
        return True
    except Exception as ex:
        log('relocate: %r' % ex)
        return False


def main():
    install_crash_guards()
    app = QApplication(sys.argv); app.setQuitOnLastWindowClosed(False)
    import ctypes
    if _is_new_build():
        if _ask_running_to_show(b'quit'):   # работает старая установленная версия — она закроется, новая встанет на её место
            log('asked running instance to quit (new build %s)' % VERSION); time.sleep(3)
    elif _ask_running_to_show():
        return
    k32 = ctypes.windll.kernel32
    h = k32.CreateMutexW(None, False, 'Global\\AIWidgetDock')
    if k32.GetLastError() == 183:   # мьютекс держит старая версия без «показаться» — закрываем её
        k32.CloseHandle(h); _kill_old_instances(); time.sleep(1.5)
        h = k32.CreateMutexW(None, False, 'Global\\AIWidgetDock')
        if k32.GetLastError() == 183 and _ask_running_to_show():
            return
    if getattr(sys, 'frozen', False) and '--here' not in sys.argv and os.path.normcase(os.path.abspath(sys.executable)) != os.path.normcase(INSTALL_EXE):
        k32.CloseHandle(h)   # копия в постоянной папке должна сама занять мьютекс
        if _relocate():
            return
        h = k32.CreateMutexW(None, False, 'Global\\AIWidgetDock')
    log('start %s %s' % (VERSION, sys.executable))
    from PyQt6.QtNetwork import QLocalServer
    srv = QLocalServer(); QLocalServer.removeServer(IPC_NAME); srv.listen(IPC_NAME)
    d = Dock(); d._ready = True; d.relayout()

    def on_conn():
        c = srv.nextPendingConnection()
        data = b''
        if c:
            if c.waitForReadyRead(800):
                data = bytes(c.readAll())
            c.disconnected.connect(c.deleteLater)
        if data.startswith(b'quit'):
            log('quit: replaced by another build'); d._quitting = True; QApplication.quit()
        else:
            d.bus.show_req.emit()
    srv.newConnection.connect(on_conn); d._srv = srv
    app.aboutToQuit.connect(lambda: log('quit'))
    QTimer.singleShot(2500, d.show_whatsnew)
    try:   # отметка «запустился»: по ней установщик понимает, что новая версия работает
        with open(os.path.join(DATA, 'started.flag'), 'w', encoding='utf-8') as f:
            f.write(VERSION)
    except Exception as ex:
        log('started flag: %r' % ex)
    QTimer.singleShot(3000, d.check_failed_update)
    threading.Thread(target=d.self_heal, daemon=True).start()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
