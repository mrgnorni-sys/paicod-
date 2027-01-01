import os
import re
from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, StencilPop, StencilPush, StencilUnUse, StencilUse
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.codeinput import CodeInput
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
import sys
import types
from pygments.lexer import RegexLexer
from pygments.style import Style
from pygments.token import Comment, Keyword, Name, Number, Operator, Punctuation, Text

class PaicodLexer(RegexLexer):
    name = "Paicod"
    aliases = ["paicod"]
    filenames = ["*.qaz"]

    tokens = {
        "root": [
            (r"//.*$", Comment.Single),
            (r"\s+", Text),
            (r"\b(on\.touch\.down|on\.touch\.move|on\.touch\.up|on\.key)\b", Name.Decorator),
            (r"\b(if|else|repeat|wait|and|or)\b", Keyword.Control),
            (
                r"\b(project|create|object|cube|circle|text|remove|wrapper_thickness|wrapping_color|wrapping_thickness|object_wrapper|exists|collide|color|size|pos|move|set|window|bg|name)\b",
                Keyword,
            ),
            (r"\b(random)\b", Name.Builtin),
            (r"\{?P_[\w\.]+\}?", Name.Variable),
            (r"-?\d+(?:\.\d+)?", Number),
            (r"==|!=|<=|>=|[=<>+\-*/]", Operator),
            (r"[(){}\[\]:.,_]", Punctuation),
            (r"[^\s(){}\[\]:.,_=<>+\-*/]+", Text),
        ]
    }

class PaicodStyle(Style):
    default_style = ""
    styles = {
        Comment.Single: "#6A9955",       # Зелёный для комментариев
        Name.Decorator: "#FFA657",       # Оранжевый для событий (on.touch...)
        Keyword.Control: "#C586C0",      # Фиолетовый для if, else, repeat, wait
        Keyword: "#569CD6",              # Светло-синий для команд (create, object)
        Name.Builtin: "#ECEC9A",         # Светло-жёлтый для random
        Name.Variable: "#9CDCFE",        # Нежно-голубой для переменных P_..
        Number: "#B5CEA8",               # Салатовый для чисел
        Operator: "#D4D4D4",             # Светло-серый для знаков =, +, -
        Punctuation: "#808080",          # Приглушённый серый для скобок и _
        Text: "#D4D4D4",                 # Обычный светлый текст
    }

# Регистрируем тему, чтобы Kivy CodeInput нашел её по имени "paicod"
_mod = types.ModuleType("pygments.styles.paicod")
_mod.PaicodStyle = PaicodStyle
sys.modules["pygments.styles.paicod"] = _mod
from pygments.styles import STYLE_MAP
STYLE_MAP["paicod"] = "paicod::PaicodStyle"

from docs import open_docs_screen
from engine import execute_paicod

Window.softinput_mode = "below_target"


def get_projects_dir():
    app = App.get_running_app()
    base = app.user_data_dir if app else os.path.dirname(os.path.abspath(__file__))
    p_dir = os.path.join(base, "projects")
    os.makedirs(p_dir, exist_ok=True)
    return p_dir


class CodeEditor(CodeInput):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._touch_start = (0, 0)
        self._is_scrolling = False

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self._touch_start = touch.pos
            self._is_scrolling = False
            touch.grab(self)
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if touch.grab_current is self:
            dx = abs(touch.x - self._touch_start[0])
            dy = abs(touch.y - self._touch_start[1])
            if dx > 12 or dy > 12:
                self._is_scrolling = True
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            if not self._is_scrolling and self.collide_point(*touch.pos):
                self.focus = False
                self.focus = True
                self.cursor = self.get_cursor_from_xy(*touch.pos)
                Clock.schedule_once(lambda dt: self.show_keyboard(), 0.05)
            return True
        return super().on_touch_up(touch)


class LineNumbersGutter(Widget):
    def __init__(self, editor, scroll_view, **kwargs):
        super().__init__(**kwargs)
        self.editor = editor
        self.scroll_view = scroll_view
        self._line_map = ["1"]
        self._tex_cache = {}
        self._cached_font_size = None

        self.bind(pos=self.redraw, size=self.redraw)
        self.scroll_view.bind(scroll_y=self.redraw, height=self.redraw)
        self.editor.bind(pos=self.redraw, size=self._schedule_rebuild, text=self._schedule_rebuild)

    def _schedule_rebuild(self, *args):
        Clock.unschedule(self.rebuild_map)
        # Увеличили задержку до 0.08с, чтобы Kivy успел завершить вставку большого текста
        Clock.schedule_once(self.rebuild_map, 0.08)

    def rebuild_map(self, *args):
        flags = getattr(self.editor, "_lines_flags", None)
        if flags:
            line_map = []
            logical_line = 1
            for flag in flags:
                if flag > 0:
                    line_map.append(str(logical_line))
                    logical_line += 1
                else:
                    line_map.append("")
            self._line_map = line_map
        else:
            count = len(self.editor.text.split("\n"))
            self._line_map = [str(i) for i in range(1, count + 1)]

        self.redraw()

    def _get_label_texture(self, num_str):
        if self._cached_font_size != self.editor.font_size:
            self._tex_cache.clear()
            self._cached_font_size = self.editor.font_size

        tex = self._tex_cache.get(num_str)
        if tex is None:
            # Ограничиваем размер кэша, чтобы не забивать память телефона
            if len(self._tex_cache) > 150:
                self._tex_cache.clear()
            lbl = CoreLabel(
                text=num_str,
                font_size=self.editor.font_size,
                font_name=self.editor.font_name,
            )
            lbl.refresh()
            tex = lbl.texture
            self._tex_cache[num_str] = tex
        return tex

    def redraw(self, *args):
        self.canvas.clear()
        if self.width <= 0 or self.height <= 0:
            return

        line_h = self.editor.line_height
        if line_h <= 0:
            return

        win_pos = self.editor.to_window(0, self.editor.top)
        _, editor_top_y = self.to_local(*win_pos)
        pad_top = self.editor.padding[1]
        first_line_top = editor_top_y - pad_top

        total_visual = len(self._line_map)
        first_idx = max(0, int((first_line_top - self.top) / line_h) - 1)
        last_idx = min(total_visual, int((first_line_top - self.y) / line_h) + 2)

        with self.canvas:
            Color(0.145, 0.145, 0.149, 1)
            Rectangle(pos=self.pos, size=self.size)

            StencilPush()
            Rectangle(pos=self.pos, size=self.size)
            StencilUse()

            Color(0.52, 0.52, 0.52, 1)
            for idx in range(first_idx, last_idx):
                num_str = self._line_map[idx]
                if not num_str:
                    continue
                tex = self._get_label_texture(num_str)
                y_top = first_line_top - idx * line_h
                y_pos = y_top - (line_h + tex.height) * 0.5
                x_pos = self.right - tex.width - 8
                Rectangle(texture=tex, pos=(x_pos, y_pos), size=tex.size)

            StencilUnUse()
            Rectangle(pos=self.pos, size=self.size)
            StencilPop()

class PaicodStudio(FloatLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(0.118, 0.118, 0.118, 1)
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._update_bg, size=self._update_bg)

        main_box = BoxLayout(orientation="vertical", size_hint=(1, 1))

        # Верхняя панель
        top_bar = BoxLayout(orientation="horizontal", size_hint_y=None, height=48, padding=4, spacing=4)
        with top_bar.canvas.before:
            Color(0.176, 0.176, 0.176, 1)
            self.top_rect = Rectangle(pos=top_bar.pos, size=top_bar.size)
        top_bar.bind(pos=lambda w, v: setattr(self.top_rect, "pos", v),
                     size=lambda w, v: setattr(self.top_rect, "size", v))

        btn_run = Button(text="Запустить", background_normal="", background_color=(0.157, 0.655, 0.271, 1),
                         bold=True, font_size="14sp")
        btn_run.bind(on_release=self.run_user_code)

        btn_save = Button(text="Сохранить", background_normal="", background_color=(0.267, 0.267, 0.267, 1),
                          font_size="14sp")
        btn_save.bind(on_release=self.save_file)

        btn_proj = Button(text="Проекты", background_normal="", background_color=(0.267, 0.267, 0.267, 1),
                          font_size="14sp")
        btn_proj.bind(on_release=self.open_projects_manager)

        btn_docs = Button(text="Справочник", background_normal="", background_color=(0, 0.478, 0.8, 1),
                          bold=True, font_size="14sp")
        btn_docs.bind(on_release=lambda x: open_docs_screen(self))

        ver_lbl = Label(text="paicod alpha_2027_1", color=(0.53, 0.53, 0.53, 1),
                        font_size="11sp", size_hint_x=1.2)

        top_bar.add_widget(btn_run)
        top_bar.add_widget(btn_save)
        top_bar.add_widget(btn_proj)
        top_bar.add_widget(btn_docs)
        top_bar.add_widget(ver_lbl)
        main_box.add_widget(top_bar)

        # Рабочая область: слева панель номеров (без растяжения), справа ScrollView с кодом
        editor_area = BoxLayout(orientation="horizontal", size_hint=(1, 1))

        self.editor_scroll = ScrollView(
            size_hint=(1, 1),
            do_scroll_x=False,
            do_scroll_y=True,
            scroll_distance=12,
            scroll_timeout=200,
        )

        starter_code = (
            "// Настройки проекта\n"
            "project(qaz.qaz)\n"
            "project:window(360, 640)\n\n"
            "// Создание текста\n"
            "create.text.(title)_(Hello world!)_x(0).y(0)\n"
        )

        self.editor = CodeEditor(
            text=starter_code,
            lexer=PaicodLexer(),
            multiline=True,
            size_hint_x=1,
            size_hint_y=None,
            height=500,
            background_normal="",
            background_color=(0.118, 0.118, 0.118, 1),
            foreground_color=(0.83, 0.83, 0.83, 1),
            cursor_color=(1, 1, 1, 1),
            font_size="15sp",
            padding=[8, 8, 8, 8],
        )
        self.editor.style = PaicodStyle
        self.editor._trigger_refresh_text()
        self.editor.bind(minimum_height=self._sync_editor_height)
        self.editor_scroll.bind(height=self._sync_editor_height)
        self.editor_scroll.add_widget(self.editor)

        self.line_numbers = LineNumbersGutter(
            editor=self.editor,
            scroll_view=self.editor_scroll,
            size_hint_x=None,
            size_hint_y=1,
            width=48,
        )

        editor_area.add_widget(self.line_numbers)
        editor_area.add_widget(self.editor_scroll)
        main_box.add_widget(editor_area)

        self.add_widget(main_box)
        self.line_numbers._schedule_rebuild()

    def _update_bg(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size

    def _sync_editor_height(self, *args):
        self.editor.height = max(self.editor_scroll.height, self.editor.minimum_height + 40)
        self.line_numbers.redraw()

    def update_line_numbers(self, *args):
        self.line_numbers._schedule_rebuild()

    def show_alert(self, title, message):
        box = BoxLayout(orientation="vertical", padding=12, spacing=10)
        lbl = Label(text=message, halign="center", valign="middle")
        lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        btn = Button(text="OK", size_hint_y=None, height=42, background_normal="",
                     background_color=(0, 0.478, 0.8, 1))
        box.add_widget(lbl)
        box.add_widget(btn)
        popup = Popup(title=title, content=box, size_hint=(0.8, 0.35))
        btn.bind(on_release=popup.dismiss)
        popup.open()

    def save_file(self, *args):
        p_dir = get_projects_dir()
        content = self.editor.text.rstrip() + "\n"
        match = re.search(r"^\s*project\(([\w\.-]+\.qaz)\)", content, re.MULTILINE)

        if match:
            self._write_project(p_dir, match.group(1), content)
        else:
            box = BoxLayout(orientation="vertical", padding=10, spacing=10)
            inp = TextInput(hint_text="my_game", multiline=False, size_hint_y=None, height=42)
            btn_ok = Button(text="Сохранить", size_hint_y=None, height=42,
                            background_normal="", background_color=(0.157, 0.655, 0.271, 1))
            box.add_widget(Label(text="Введите название файла:"))
            box.add_widget(inp)
            box.add_widget(btn_ok)
            popup = Popup(title="Сохранение проекта", content=box, size_hint=(0.8, 0.38))

            def confirm_save(btn):
                name = inp.text.strip()
                if name:
                    if not name.endswith(".qaz"):
                        name += ".qaz"
                    popup.dismiss()
                    self._write_project(p_dir, name, content)

            btn_ok.bind(on_release=confirm_save)
            popup.open()

    def _write_project(self, p_dir, filename, content):
        filepath = os.path.join(p_dir, filename)
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            self.show_alert("Сохранено", f"Проект сохранен в:\nprojects/{filename}")
        except Exception as e:
            self.show_alert("Ошибка", f"Не удалось сохранить:\n{e}")

    def open_projects_manager(self, *args):
        p_dir = get_projects_dir()
        mgr = FloatLayout()
        with mgr.canvas.before:
            Color(0.118, 0.118, 0.118, 1)
            r = Rectangle(pos=mgr.pos, size=mgr.size)
        mgr.bind(pos=lambda w, v: setattr(r, "pos", v), size=lambda w, v: setattr(r, "size", v))

        layout = BoxLayout(orientation="vertical")
        top = BoxLayout(orientation="horizontal", size_hint_y=None, height=48, padding=4, spacing=8)
        btn_close = Button(text="Закрыть", size_hint_x=None, width=110, background_normal="",
                           background_color=(0.863, 0.208, 0.271, 1), bold=True)
        btn_close.bind(on_release=lambda x: self.remove_widget(mgr))
        top.add_widget(btn_close)
        top.add_widget(Label(text="Проекты (папка projects)", bold=True))
        layout.add_widget(top)

        scroll = ScrollView()
        list_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=6, padding=10)
        list_box.bind(minimum_height=list_box.setter("height"))
        scroll.add_widget(list_box)
        layout.add_widget(scroll)

        def refresh_files():
            list_box.clear_widgets()
            files = sorted(f for f in os.listdir(p_dir) if f.endswith(".qaz"))
            if not files:
                list_box.add_widget(Label(text="Папка projects пуста", size_hint_y=None, height=40))
                return
            for fname in files:
                row = BoxLayout(orientation="horizontal", size_hint_y=None, height=48, spacing=6)
                btn_open = Button(text=f"Файл: {fname}", halign="left", background_normal="",
                                  background_color=(0.2, 0.2, 0.22, 1))
                btn_del = Button(text="Удалить", size_hint_x=None, width=95, background_normal="",
                                 background_color=(0.863, 0.208, 0.271, 1))

                def make_open(fn):
                    def _open(btn):
                        with open(os.path.join(p_dir, fn), "r", encoding="utf-8") as f:
                            self.editor.text = f.read()
                        self.update_line_numbers()
                        self.remove_widget(mgr)
                    return _open

                def make_del(fn):
                    def _del(btn):
                        os.remove(os.path.join(p_dir, fn))
                        refresh_files()
                    return _del

                btn_open.bind(on_release=make_open(fname))
                btn_del.bind(on_release=make_del(fname))
                row.add_widget(btn_open)
                row.add_widget(btn_del)
                list_box.add_widget(row)

        refresh_files()
        mgr.add_widget(layout)
        self.add_widget(mgr)

    def run_user_code(self, *args):
        self.editor.focus = False
        execute_paicod(self, self.editor.text, self.show_alert)


class PaicodApp(App):
    def build(self):
        return PaicodStudio()


if __name__ == "__main__":
    PaicodApp().run()
