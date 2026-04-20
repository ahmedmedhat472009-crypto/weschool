"""
WE SCHOOLS — Android App (Kivy)
Team 3: Ahmed Medhat, Malak El Masry, Amar Ahmed,
        Moamen Ashraf, Salma Sleem, Tarek Hamdy
"""

import math
import json
import random
import datetime
import threading
from pathlib import Path

from kivy.app import App
from kivy.uix.screenmanager import ScreenManager, Screen, SlideTransition
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.widget import Widget
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.clock import Clock
from kivy.utils import get_color_from_hex
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.anchorlayout import AnchorLayout

try:
    from android.permissions import request_permissions, Permission
    from android.storage import primary_external_storage_path
    IS_ANDROID = True
except ImportError:
    IS_ANDROID = False

try:
    from plyer import filechooser, notification
    HAS_PLYER = True
except ImportError:
    HAS_PLYER = False

try:
    import fitz
    HAS_PDF = True
except ImportError:
    HAS_PDF = False

# ── Colours ────────────────────────────────────────────────────────────────────
BG      = get_color_from_hex("#0a0e1a")
CARD    = get_color_from_hex("#111827")
ACC     = get_color_from_hex("#f59e0b")
ACC2    = get_color_from_hex("#3b82f6")
RED     = get_color_from_hex("#ef4444")
GREEN   = get_color_from_hex("#10b981")
TEXT    = get_color_from_hex("#f1f5f9")
MUTED   = get_color_from_hex("#94a3b8")
BORDER  = get_color_from_hex("#1e293b")

TEAM = ["Ahmed Medhat","Malak El Masry","Amar Ahmed",
        "Moamen Ashraf","Salma Sleem","Tarek Hamdy"]
MOTIVATIONS = [
    "You are doing great!",
    "Keep pushing — you've got this!",
    "Every page brings you closer to success!",
    "Champions study one page at a time.",
    "Stay focused — your future self will thank you!",
    "Consistency is your superpower!",
]
SHOP_ITEMS = [
    {"label":"30 min break","cost":100},
    {"label":"1 hr break",  "cost":200},
    {"label":"1.5 hr break","cost":300},
    {"label":"2 hr break",  "cost":400},
    {"label":"3 hr break",  "cost":600},
]
DATA_FILE = Path("weschools_data.json")

def load_data():
    if DATA_FILE.exists():
        try: return json.loads(DATA_FILE.read_text())
        except: pass
    return {}

def save_data(d):
    DATA_FILE.write_text(json.dumps(d, indent=2))

def hhmm_to_min(s):
    h,m = map(int, s.split(":"))
    return h*60+m

def fmt2(n): return str(n).zfill(2)
def min_to_hhmm(m): return f"{fmt2(m//60)}:{fmt2(m%60)}"

def build_timetable(subjects, hpd, dpw, wake, lunch):
    if not subjects: return []
    daily = min(max(int(hpd),2),5)*60
    n = len(subjects)
    weights = [n-i for i in range(n)]
    tw = sum(weights)
    smins = [round((weights[i]/tw)*daily) for i in range(n)]
    be = hhmm_to_min(wake)+30
    ls = hhmm_to_min(lunch)
    le = ls+45
    days = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
    slots = []
    for d in range(min(int(dpw),7)):
        cur = be
        for si,subj in enumerate(subjects):
            rem = smins[si]; ts = max(1,math.ceil(smins[si]/50)); sis=0
            while rem>0:
                if ls<=cur<le: cur=le
                chunk=min(rem,50); st=cur
                end = ls if st<ls<st+chunk else st+chunk
                act = end-st
                tp = subj.get("pages",0)
                ps = math.floor((sis/ts)*tp)+1 if tp else None
                pe = min(math.floor(((sis+1)/ts)*tp),tp) if tp else None
                slots.append({"day":days[d],"subject":subj["name"],
                    "start":st,"end":end,"duration":act,
                    "page_start":ps,"page_end":pe,"total_pages":tp})
                rem-=act; cur=end+10; sis+=1
                if ls<=cur<le: cur=le
    return slots

# ── Styled helpers ─────────────────────────────────────────────────────────────
def dark_label(text, size=14, bold=False, color=None, **kw):
    return Label(text=text, font_size=dp(size),
                 color=color or TEXT, bold=bold,
                 **kw)

def amber_btn(text, on_press, height=dp(44), width=None, color=ACC):
    kw = {"size_hint_x": None, "width": width} if width else {}
    btn = Button(text=text, background_color=color,
                 color=get_color_from_hex("#0a0e1a"),
                 font_size=dp(13), bold=True,
                 size_hint_y=None, height=height,
                 background_normal="", **kw)
    btn.bind(on_press=on_press)
    return btn

def card_box(orientation="vertical", padding=dp(12), spacing=dp(6), **kw):
    b = BoxLayout(orientation=orientation, padding=padding,
                  spacing=spacing, size_hint_y=None, **kw)
    with b.canvas.before:
        Color(*CARD)
        b._rect = RoundedRectangle(pos=b.pos, size=b.size, radius=[dp(10)])
    b.bind(pos=lambda w,v: setattr(w._rect,"pos",v),
           size=lambda w,v: setattr(w._rect,"size",v))
    return b

# ══════════════════════════════════════════════════════════════════════════════
#  SCREENS
# ══════════════════════════════════════════════════════════════════════════════

class BaseScreen(Screen):
    def __init__(self, app_ref, **kw):
        super().__init__(**kw)
        self.app = app_ref
        with self.canvas.before:
            Color(*BG)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda w,v: setattr(w._bg,"pos",v),
                  size=lambda w,v: setattr(w._bg,"size",v))

class SetupScreen(BaseScreen):
    def __init__(self, app_ref, **kw):
        super().__init__(app_ref, name="setup", **kw)
        self._build()

    def _build(self):
        root = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))

        root.add_widget(dark_label("📚  WE SCHOOLS", size=20, bold=True,
                                    color=ACC, size_hint_y=None, height=dp(40)))
        root.add_widget(dark_label("Add Subjects  (Weakest → Strongest)",
                                    size=12, color=MUTED,
                                    size_hint_y=None, height=dp(24)))

        # Subject entry row
        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        self.subj_input = TextInput(hint_text="Subject name", multiline=False,
                                     background_color=BORDER, foreground_color=TEXT,
                                     font_size=dp(14), padding=[dp(10),dp(10)])
        row.add_widget(self.subj_input)
        row.add_widget(amber_btn("+ Add", self._add_subject, width=dp(90)))
        root.add_widget(row)

        # Subject list
        sv = ScrollView(size_hint_y=0.35)
        self.subj_list = BoxLayout(orientation="vertical", spacing=dp(4),
                                    size_hint_y=None, padding=[0,dp(4)])
        self.subj_list.bind(minimum_height=self.subj_list.setter("height"))
        sv.add_widget(self.subj_list)
        root.add_widget(sv)

        # Config
        root.add_widget(dark_label("⚙️  Configuration", size=13, bold=True,
                                    color=ACC, size_hint_y=None, height=dp(32)))
        cfg = GridLayout(cols=2, size_hint_y=None, height=dp(130),
                          spacing=dp(6), padding=[dp(4),0])
        self.inputs = {}
        fields = [("Hours/day (2-5)", "hours","3"),
                  ("Days/week (1-7)", "days", "5"),
                  ("Wake time (HH:MM)","wake","07:00"),
                  ("Lunch time (HH:MM)","lunch","13:00")]
        for label, key, default in fields:
            cfg.add_widget(dark_label(label, size=11, color=MUTED))
            ti = TextInput(text=default, multiline=False,
                           background_color=BORDER, foreground_color=TEXT,
                           font_size=dp(13), padding=[dp(8),dp(8)],
                           size_hint_y=None, height=dp(36))
            self.inputs[key] = ti
            cfg.add_widget(ti)
        root.add_widget(cfg)

        root.add_widget(amber_btn("🗓  Generate My Study Timetable",
                                   self._generate, height=dp(52)))
        self.add_widget(root)
        self._refresh_list()

    def _refresh_list(self):
        self.subj_list.clear_widgets()
        colors_hex = [RED, get_color_from_hex("#f97316"), ACC, GREEN, ACC2]
        for i, s in enumerate(self.app.subjects):
            col = colors_hex[i % len(colors_hex)]
            row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
            with row.canvas.before:
                Color(*CARD); RoundedRectangle(pos=row.pos, size=row.size, radius=[dp(8)])
            row.add_widget(Label(text=f"#{i+1}", color=col, font_size=dp(13),
                                  bold=True, size_hint_x=None, width=dp(36)))
            row.add_widget(Label(text=s["name"], color=TEXT, font_size=dp(13),
                                  halign="left", text_size=(None,None)))
            pdf_txt = f"📄 {s['pages']}p" if s.get("pages") else "No PDF"
            row.add_widget(Label(text=pdf_txt, color=GREEN if s.get("pages") else MUTED,
                                  font_size=dp(11), size_hint_x=None, width=dp(70)))
            row.add_widget(amber_btn("PDF", lambda e,idx=i: self._upload_pdf(idx),
                                      width=dp(52), height=dp(36), color=ACC2))
            row.add_widget(amber_btn("✕", lambda e,idx=i: self._del(idx),
                                      width=dp(36), height=dp(36), color=RED))
            self.subj_list.add_widget(row)

    def _add_subject(self, *_):
        name = self.subj_input.text.strip()
        if not name: return
        self.app.subjects.append({"name":name,"file":None,"pages":0,"page_texts":[]})
        self.subj_input.text = ""
        self._refresh_list()
        self.app.save()

    def _del(self, idx):
        self.app.subjects.pop(idx)
        self._refresh_list(); self.app.save()

    def _upload_pdf(self, idx):
        if HAS_PLYER:
            try:
                filechooser.open_file(on_selection=lambda s: self._pdf_selected(idx,s),
                                      filters=["*.pdf"])
            except Exception:
                self._show_msg("PDF Picker", "Could not open file picker.")
        else:
            self._show_msg("PDF Upload", "Install plyer for file picking:\npip install plyer")

    def _pdf_selected(self, idx, selection):
        if not selection: return
        path = selection[0]
        if HAS_PDF:
            try:
                doc = fitz.open(path)
                pages = [doc[p].get_text() for p in range(min(len(doc),80))]
                self.app.subjects[idx].update({"file":path,"pages":len(doc),"page_texts":pages})
            except Exception:
                self.app.subjects[idx].update({"file":path,"pages":0,"page_texts":[]})
        else:
            self.app.subjects[idx].update({"file":path,"pages":0,"page_texts":[]})
        self._refresh_list(); self.app.save()

    def _generate(self, *_):
        if not self.app.subjects:
            self._show_msg("Error","Add at least one subject first!"); return
        self.app.timetable = build_timetable(
            self.app.subjects,
            int(self.inputs["hours"].text or 3),
            int(self.inputs["days"].text or 5),
            self.inputs["wake"].text or "07:00",
            self.inputs["lunch"].text or "13:00",
        )
        self.app.save()
        self.app.sm.transition = SlideTransition(direction="left")
        self.app.sm.current = "timetable"

    def _show_msg(self, title, msg):
        Popup(title=title, content=Label(text=msg, color=TEXT),
              size_hint=(0.8, 0.3)).open()

class TimetableScreen(BaseScreen):
    def __init__(self, app_ref, **kw):
        super().__init__(app_ref, name="timetable", **kw)

    def on_enter(self):
        self.clear_widgets()
        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(6))
        root.add_widget(dark_label("📅  Study Schedule", size=18, bold=True,
                                    color=ACC, size_hint_y=None, height=dp(40)))
        if not self.app.timetable:
            root.add_widget(dark_label("No timetable yet.\nGo to Setup first.",
                                        size=14, color=MUTED, halign="center"))
            self.add_widget(root); return

        sv = ScrollView()
        content = BoxLayout(orientation="vertical", spacing=dp(8),
                             size_hint_y=None, padding=[0,dp(4)])
        content.bind(minimum_height=content.setter("height"))
        col_hex = [RED, get_color_from_hex("#f97316"), ACC, GREEN, ACC2]
        grouped = {}
        for sl in self.app.timetable:
            grouped.setdefault(sl["day"],[]).append(sl)
        for day in ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]:
            if day not in grouped: continue
            day_box = card_box()
            day_box.add_widget(dark_label(day, size=14, bold=True, color=ACC))
            for sl in grouped[day]:
                ci = self.app.timetable.index(sl) % len(col_hex)
                row = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(8))
                row.add_widget(Widget(size_hint_x=None, width=dp(4)))
                info = BoxLayout(orientation="vertical")
                info.add_widget(Label(text=sl["subject"], color=TEXT,
                                       font_size=dp(13), bold=True, halign="left",
                                       text_size=(None,None)))
                time_str = f"{min_to_hhmm(sl['start'])} – {min_to_hhmm(sl['end'])}  ·  {sl['duration']} min"
                if sl.get("page_start"):
                    pe = sl.get("page_end","")
                    pg = f"📄 pp.{sl['page_start']}–{pe} / {sl['total_pages']}"
                    time_str += f"   {pg}"
                info.add_widget(Label(text=time_str, color=MUTED, font_size=dp(11),
                                       halign="left", text_size=(None,None)))
                row.add_widget(info)
                day_box.height = dp(56)*len(grouped[day])+dp(40)
                day_box.add_widget(row)
            content.add_widget(day_box)
        sv.add_widget(content)
        root.add_widget(sv)
        self.add_widget(root)

class HomeworkScreen(BaseScreen):
    def __init__(self, app_ref, **kw):
        super().__init__(app_ref, name="homework", **kw)
        self._build()

    def _build(self):
        self.root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        self.root.add_widget(dark_label("📝  Homework", size=18, bold=True,
                                         color=ACC, size_hint_y=None, height=dp(40)))
        form = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(160),
                          spacing=dp(6))
        self.hw_subj = TextInput(hint_text="Subject", multiline=False,
                                  background_color=BORDER, foreground_color=TEXT,
                                  font_size=dp(13), size_hint_y=None, height=dp(38))
        self.hw_task = TextInput(hint_text="Task description", multiline=False,
                                  background_color=BORDER, foreground_color=TEXT,
                                  font_size=dp(13), size_hint_y=None, height=dp(38))
        self.hw_date = TextInput(hint_text="Deadline YYYY-MM-DD", multiline=False,
                                  background_color=BORDER, foreground_color=TEXT,
                                  font_size=dp(13), size_hint_y=None, height=dp(38))
        for w in [self.hw_subj, self.hw_task, self.hw_date]:
            form.add_widget(w)
        form.add_widget(amber_btn("+ Add Homework", self._add, height=dp(40)))
        self.root.add_widget(form)
        sv = ScrollView()
        self.hw_list = BoxLayout(orientation="vertical", spacing=dp(6),
                                  size_hint_y=None)
        self.hw_list.bind(minimum_height=self.hw_list.setter("height"))
        sv.add_widget(self.hw_list)
        self.root.add_widget(sv)
        self.add_widget(self.root)
        self._refresh()

    def _add(self, *_):
        s,t,d = self.hw_subj.text.strip(), self.hw_task.text.strip(), self.hw_date.text.strip()
        if not s or not t or not d: return
        try: dl = datetime.date.fromisoformat(d)
        except: return
        days_left = (dl - datetime.date.today()).days
        sug = ("Overdue!" if days_left<=0 else "Due tomorrow!" if days_left==1
               else f"Start ASAP ({days_left} days)" if days_left<=3
               else f"Start {max(1,days_left-2)} days before deadline")
        import time
        self.app.homeworks.append({"id":str(time.time()),"subject":s,
                                    "task":t,"deadline":d,"suggested":sug})
        self.hw_subj.text = self.hw_task.text = self.hw_date.text = ""
        self.app.save(); self._refresh()

    def _refresh(self):
        self.hw_list.clear_widgets()
        for hw in sorted(self.app.homeworks, key=lambda h: h["deadline"]):
            try: dl = (datetime.date.fromisoformat(hw["deadline"])-datetime.date.today()).days
            except: dl=99
            uc = RED if dl<=1 else get_color_from_hex("#f97316") if dl<=3 else GREEN
            card = card_box()
            card.height = dp(80)
            card.add_widget(Label(text=hw["subject"], color=TEXT, font_size=dp(13),
                                   bold=True, halign="left", text_size=(None,None)))
            card.add_widget(Label(text=hw["task"], color=MUTED, font_size=dp(11),
                                   halign="left", text_size=(None,None)))
            dl_txt = f"⚠️  {dl} days left" if dl>1 else "🔴  Due tomorrow!" if dl==1 else "❌  Overdue!"
            card.add_widget(Label(text=dl_txt, color=uc, font_size=dp(11),
                                   halign="left", text_size=(None,None)))
            card.add_widget(Label(text=f"💡  {hw['suggested']}", color=ACC2,
                                   font_size=dp(10), halign="left", text_size=(None,None)))
            self.hw_list.add_widget(card)

class ShopScreen(BaseScreen):
    def __init__(self, app_ref, **kw):
        super().__init__(app_ref, name="shop", **kw)
        self._build()

    def _build(self):
        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        root.add_widget(dark_label("🛒  Break Shop", size=18, bold=True,
                                    color=ACC, size_hint_y=None, height=dp(40)))
        self.pts_lbl = dark_label(f"{self.app.week_points}  /  600 pts",
                                   size=22, bold=True, color=ACC,
                                   size_hint_y=None, height=dp(50))
        root.add_widget(self.pts_lbl)

        grid = GridLayout(cols=2, spacing=dp(8), size_hint_y=None,
                           height=dp(len(SHOP_ITEMS)*80//2 + 80))
        for item in SHOP_ITEMS:
            card = card_box(padding=dp(8), spacing=dp(4))
            card.height = dp(100)
            card.add_widget(dark_label(item["label"], size=12, bold=True))
            card.add_widget(dark_label(f"{item['cost']} pts", size=11, color=ACC))
            card.add_widget(amber_btn("Buy", lambda e,it=item: self._buy(it),
                                       height=dp(34)))
            grid.add_widget(card)
        root.add_widget(grid)
        root.add_widget(Widget())
        self.add_widget(root)

    def on_enter(self):
        self.pts_lbl.text = f"{self.app.week_points}  /  600 pts"

    def _buy(self, item):
        if self.app.week_points < item["cost"]:
            Popup(title="Not enough points",
                  content=Label(text=f"Need {item['cost']} pts", color=TEXT),
                  size_hint=(0.7,0.25)).open()
            return
        self.app.week_points -= item["cost"]
        self.app.save()
        self.pts_lbl.text = f"{self.app.week_points}  /  600 pts"
        Popup(title="Break purchased!",
              content=Label(text=f"Enjoy your {item['label']}! ☕\n{random.choice(TEAM)}: {random.choice(MOTIVATIONS)}",
                            color=TEXT, halign="center"),
              size_hint=(0.8,0.35)).open()

class CalculatorScreen(BaseScreen):
    def __init__(self, app_ref, **kw):
        super().__init__(app_ref, name="calculator", **kw)
        self._expr = ""
        self._build()

    def _build(self):
        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        root.add_widget(dark_label("🧮  Calculator", size=18, bold=True,
                                    color=ACC, size_hint_y=None, height=dp(40)))
        self.disp = Label(text="0", font_size=dp(32), color=ACC,
                           halign="right", size_hint_y=None, height=dp(70),
                           text_size=(Window.width - dp(20), None))
        self.expr_lbl = Label(text="", font_size=dp(13), color=MUTED,
                               halign="right", size_hint_y=None, height=dp(24),
                               text_size=(Window.width - dp(20), None))
        root.add_widget(self.expr_lbl)
        root.add_widget(self.disp)

        btns = [["C","←","%","÷"],["7","8","9","×"],
                ["4","5","6","−"],["1","2","3","+"],["0","00",".","="]]
        grid = GridLayout(cols=4, spacing=dp(6))
        for row in btns:
            for k in row:
                c = ACC if k in "÷×−+=" else get_color_from_hex("#374151") if k in "C←%" else BORDER
                b = Button(text=k, background_color=c, color=TEXT if k not in "÷×−+=" else get_color_from_hex("#0a0e1a"),
                            font_size=dp(18), bold=True, background_normal="")
                b.bind(on_press=lambda e,key=k: self._press(key))
                grid.add_widget(b)
        root.add_widget(grid)
        self.add_widget(root)

    def _press(self, k):
        d = self.disp.text
        if k=="C": self.disp.text="0"; self._expr=""; self.expr_lbl.text=""; return
        if k=="←": self.disp.text = d[:-1] if len(d)>1 else "0"; return
        if k=="=":
            full = self._expr + ("" if d=="0" else d)
            try:
                r = round(eval(full.replace("÷","/").replace("×","*").replace("−","-"),{"__builtins__":{}},{}),10)
                self.disp.text = str(r); self._expr = ""; self.expr_lbl.text=""
            except: self.disp.text="Error"; self._expr=""
            return
        if k in "÷×−+":
            self._expr += ("" if d=="0" else d)+k
            self.expr_lbl.text = self._expr; self.disp.text="0"; return
        if k=="%":
            try: self.disp.text=str(float(d)/100)
            except: pass; return
        if k==".":
            if "." not in d: self.disp.text=d+"."
            return
        if k=="00": self.disp.text = "0" if d=="0" else d+"00"; return
        self.disp.text = k if d=="0" else d+k

class CreditsScreen(BaseScreen):
    def __init__(self, app_ref, **kw):
        super().__init__(app_ref, name="credits", **kw)
        self._build()

    def _build(self):
        root = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(10))
        root.add_widget(dark_label("🌟  WE SCHOOLS", size=22, bold=True,
                                    color=ACC, size_hint_y=None, height=dp(50)))
        root.add_widget(dark_label("Study Companion  ·  Team 3", size=13,
                                    color=MUTED, size_hint_y=None, height=dp(28)))
        roles = ["Lead Developer","UI/UX Designer","Algorithm Design",
                 "Backend / Data","Content Writer","Project Manager"]
        grid = GridLayout(cols=2, spacing=dp(8), size_hint_y=None, height=dp(300))
        for name, role in zip(TEAM, roles):
            card = card_box(padding=dp(10), spacing=dp(4))
            card.height = dp(70)
            card.add_widget(dark_label(name[0], size=18, bold=True, color=ACC))
            card.add_widget(dark_label(name, size=11, bold=True))
            card.add_widget(dark_label(role, size=10, color=MUTED))
            grid.add_widget(card)
        root.add_widget(grid)
        root.add_widget(dark_label("Built with ❤️ for students", size=11,
                                    color=MUTED, size_hint_y=None, height=dp(30)))
        root.add_widget(Widget())
        self.add_widget(root)

# ══════════════════════════════════════════════════════════════════════════════
#  NAVIGATION BAR
# ══════════════════════════════════════════════════════════════════════════════

class NavBar(BoxLayout):
    def __init__(self, sm, **kw):
        super().__init__(size_hint_y=None, height=dp(52),
                          spacing=dp(2), padding=[dp(4),dp(4)], **kw)
        self.sm = sm
        with self.canvas.before:
            Color(*CARD)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda w,v: setattr(w._bg,"pos",v),
                  size=lambda w,v: setattr(w._bg,"size",v))
        tabs = [("📚","setup"),("📅","timetable"),("📝","homework"),
                ("🛒","shop"),("🧮","calculator"),("🌟","credits")]
        for icon, name in tabs:
            b = Button(text=icon, font_size=dp(20), background_normal="",
                        background_color=BORDER, color=TEXT, bold=True)
            b.bind(on_press=lambda e,n=name: self._go(n))
            self.add_widget(b)
        self._btns = {name: self.children[len(tabs)-1-i]
                      for i,(icon,name) in enumerate(tabs)}

    def _go(self, name):
        for n,b in self._btns.items():
            b.background_color = ACC if n==name else BORDER
            b.color = get_color_from_hex("#0a0e1a") if n==name else TEXT
        self.sm.current = name

# ══════════════════════════════════════════════════════════════════════════════
#  MAIN APP
# ══════════════════════════════════════════════════════════════════════════════

class WeSchoolsAndroid(App):
    def build(self):
        Window.clearcolor = get_color_from_hex("#0a0e1a")

        # Load state
        d = load_data()
        self.subjects    = d.get("subjects",[])
        self.timetable   = d.get("timetable",[])
        self.homeworks   = d.get("homeworks",[])
        self.week_points = d.get("week_points",0)

        if IS_ANDROID:
            request_permissions([Permission.READ_EXTERNAL_STORAGE,
                                  Permission.WRITE_EXTERNAL_STORAGE,
                                  Permission.RECEIVE_BOOT_COMPLETED])

        # Screen manager
        self.sm = ScreenManager()
        self.sm.add_widget(SetupScreen(self))
        self.sm.add_widget(TimetableScreen(self))
        self.sm.add_widget(HomeworkScreen(self))
        self.sm.add_widget(ShopScreen(self))
        self.sm.add_widget(CalculatorScreen(self))
        self.sm.add_widget(CreditsScreen(self))

        nav = NavBar(self.sm)

        root = BoxLayout(orientation="vertical")
        root.add_widget(nav)
        root.add_widget(self.sm)

        # Alarm clock ticker every 30 s
        Clock.schedule_interval(self._tick, 30)

        return root

    def save(self):
        save_data({"subjects":self.subjects,"timetable":self.timetable,
                    "homeworks":self.homeworks,"week_points":self.week_points})

    def _tick(self, dt):
        if not self.timetable: return
        now = datetime.datetime.now()
        nm  = now.hour*60+now.minute
        dm  = {0:"Mon",1:"Tue",2:"Wed",3:"Thu",4:"Fri",5:"Sat",6:"Sun"}
        today = dm[now.weekday()]
        for sl in self.timetable:
            if sl["day"]==today and sl["start"]==nm:
                self._alarm(sl); break

    def _alarm(self, sl):
        member = random.choice(TEAM)
        note   = random.choice(MOTIVATIONS)
        pg = ""
        if sl.get("page_start"):
            pg = f"\n📄  Pages {sl['page_start']}–{sl.get('page_end',sl['page_start'])} of {sl['total_pages']}"

        content = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(10))
        content.add_widget(Label(text=f"⏰  {sl['subject']}", font_size=dp(18),
                                  bold=True, color=ACC))
        content.add_widget(Label(text=f"{min_to_hhmm(sl['start'])} – {min_to_hhmm(sl['end'])}{pg}",
                                  font_size=dp(13), color=TEXT))
        content.add_widget(Label(text=f"💡  {member}: {note}", font_size=dp(12),
                                  color=MUTED, text_size=(Window.width*0.7, None),
                                  halign="center"))
        btns = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(44))
        popup = Popup(title="📚 Study Time!", content=content,
                       size_hint=(0.9,0.55), background_color=CARD)

        def _start(*_):
            self.week_points = min(self.week_points+100, 600)
            self.save(); popup.dismiss()

        def _extend(*_):
            self.week_points = min(self.week_points+10, 600)
            self.save(); popup.dismiss()

        btns.add_widget(amber_btn("✅ +100 pts", _start, color=GREEN))
        btns.add_widget(amber_btn("⏱ +10 min", _extend, color=ACC))
        btns.add_widget(amber_btn("⏩ Skip", lambda *_: popup.dismiss(), color=RED))
        content.add_widget(btns)
        popup.open()

        if HAS_PLYER:
            try:
                notification.notify(title="WE SCHOOLS — Study Time!",
                                     message=sl["subject"], timeout=10)
            except Exception:
                pass

if __name__ == "__main__":
    WeSchoolsAndroid().run()
