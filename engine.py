import random
import re
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle, StencilPop, StencilPush, StencilUnUse, StencilUse
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget


class PaicodCanvas(Widget):
    def __init__(self, win_w, win_h, on_down, on_move, on_up, **kwargs):
        super().__init__(**kwargs)
        self.win_w = win_w
        self.win_h = win_h
        self.bg_rgb = (24, 24, 24)
        self.objects = {}
        self.text_labels = {}
        self.on_down_cb = on_down
        self.on_move_cb = on_move
        self.on_up_cb = on_up
        self.bind(pos=self.redraw, size=self.redraw)

    def _to_canvas_xy(self, touch):
        scale = min(self.width / self.win_w, self.height / self.win_h) if self.win_w and self.win_h else 1
        cx, cy = self.center_x, self.center_y
        px = int((touch.x - cx) / scale)
        py = int((touch.y - cy) / scale)
        return px, py

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            px, py = self._to_canvas_xy(touch)
            self.on_down_cb(px, py)
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if self.collide_point(*touch.pos):
            px, py = self._to_canvas_xy(touch)
            self.on_move_cb(px, py)
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if self.collide_point(*touch.pos):
            px, py = self._to_canvas_xy(touch)
            self.on_up_cb(px, py)
            return True
        return super().on_touch_up(touch)

    def redraw(self, *args):
        self.canvas.clear()
        for lbl in list(self.text_labels.values()):
            if lbl.parent:
                self.remove_widget(lbl)

        if self.width <= 0 or self.height <= 0:
            return

        scale = min(self.width / self.win_w, self.height / self.win_h)
        view_w = self.win_w * scale
        view_h = self.win_h * scale
        vx = self.center_x - view_w / 2
        vy = self.center_y - view_h / 2

        with self.canvas:
            # Фон холста и белая рамка
            Color(self.bg_rgb[0] / 255.0, self.bg_rgb[1] / 255.0, self.bg_rgb[2] / 255.0, 1)
            Rectangle(pos=(vx, vy), size=(view_w, view_h))
            Color(1, 1, 1, 1)
            Line(rectangle=(vx, vy, view_w, view_h), width=1.5)

            # Обрезка отрисовки по границам окна проекта
            StencilPush()
            Rectangle(pos=(vx, vy), size=(view_w, view_h))
            StencilUse()

            for name, obj in self.objects.items():
                sx = self.center_x + obj["x"] * scale
                sy = self.center_y + obj["y"] * scale

                if obj["type"] in ("cube", "circle"):
                    r, g, b = [max(0, min(255, c)) / 255.0 for c in obj["color"]]
                    w = obj["width"] * scale
                    h = obj["height"] * scale
                    left = sx - w / 2
                    bottom = sy - h / 2

                    Color(r, g, b, 1)
                    if obj["type"] == "cube":
                        Rectangle(pos=(left, bottom), size=(w, h))
                    else:
                        Ellipse(pos=(left, bottom), size=(w, h))

                    wt = obj["wrap_thickness"]
                    if wt > 0:
                        wr, wg, wb = [max(0, min(255, c)) / 255.0 for c in obj["wrap_color"]]
                        Color(wr, wg, wb, 1)
                        if obj["type"] == "cube":
                            Line(rectangle=(left, bottom, w, h), width=max(1, wt * scale * 0.5))
                        else:
                            Line(ellipse=(left, bottom, w, h), width=max(1, wt * scale * 0.5))

                elif obj["type"] == "text":
                    tr, tg, tb = [max(0, min(255, c)) / 255.0 for c in obj["color"]]
                    lbl = self.text_labels.get(name)
                    if not lbl:
                        lbl = Label(bold=True)
                        self.text_labels[name] = lbl
                    lbl.text = obj["text"]
                    lbl.color = (tr, tg, tb, 1)
                    lbl.font_size = max(10, int(15 * scale))
                    lbl.texture_update()
                    lbl.size = lbl.texture_size
                    lbl.center = (sx, sy)
                    if not lbl.parent:
                        self.add_widget(lbl)

            StencilUnUse()
            Rectangle(pos=(vx, vy), size=(view_w, view_h))
            StencilPop()


def execute_paicod(parent_layout, code, show_alert):
    project_name = "Untitled.qaz"
    win_width, win_height = 400, 400
    raw_lines = code.strip().split("\n")

    raw_commands = []
    for line_num, raw_line in enumerate(raw_lines, 1):
        line = raw_line.strip()
        if not line or line.startswith("//"):
            continue
        proj_match = re.match(r"^project\(([\w\.-]+\.qaz)\)$", line)
        if proj_match:
            project_name = proj_match.group(1)
            continue
        win_match = re.match(r"^project:\s*window\((\d+),\s*(\d+)\)$", line)
        if win_match:
            win_width = max(10, int(win_match.group(1)))
            win_height = max(10, int(win_match.group(2)))
            continue
        raw_commands.append((line_num, line))

    main_commands = []
    key_handlers = {}
    touch_down_handlers = []
    touch_move_handlers = []
    touch_up_handlers = []

    i = 0
    while i < len(raw_commands):
        line_num, line = raw_commands[i]
        key_m = re.match(r"^on\.key\(([\w]+)\)\s*\{$", line)
        t_down_m = re.match(r"^on\.touch\.down\s*\{$", line)
        t_move_m = re.match(r"^on\.touch\.move\s*\{$", line)
        t_up_m = re.match(r"^on\.touch\.up\s*\{$", line)

        if key_m or t_down_m or t_move_m or t_up_m:
            block = []
            depth = 1
            j = i + 1
            while j < len(raw_commands) and depth > 0:
                b_num, b_line = raw_commands[j]
                if b_line.endswith("{"):
                    depth += 1
                elif b_line == "}":
                    depth -= 1
                    if depth == 0:
                        break
                block.append((b_num, b_line))
                j += 1

            if depth != 0:
                show_alert("Ошибка блока", f"Строка {line_num}: Блок события не закрыт '}}'")
                return

            if key_m:
                key_handlers.setdefault(key_m.group(1), []).append(block)
            elif t_down_m:
                touch_down_handlers.append(block)
            elif t_move_m:
                touch_move_handlers.append(block)
            elif t_up_m:
                touch_up_handlers.append(block)
            i = j + 1
        else:
            main_commands.append((line_num, line))
            i += 1

    def build_block_pairs(cmds):
        stack = []
        pairs = {}
        for idx, (l_num, l_text) in enumerate(cmds):
            if re.match(r"^repeat\((.+)\)\s*\{$", l_text):
                stack.append([idx, "repeat", None])
            elif re.match(r"^if\s*\((.+)\)\s*\{$", l_text):
                stack.append([idx, "if", None])
            elif re.match(r"^\}\s*else\s*\{$", l_text):
                if not stack or stack[-1][1] != "if" or stack[-1][2] is not None:
                    return None, l_num
                stack[-1][2] = idx
            elif l_text == "}":
                if not stack:
                    return None, l_num
                start_idx, b_type, else_idx = stack.pop()
                pairs[start_idx] = (idx, b_type, else_idx)
        if stack:
            return None, cmds[stack[-1][0]][0]
        return pairs, None

    main_blocks, err_line = build_block_pairs(main_commands)
    if err_line:
        show_alert("Ошибка блока", f"Строка {err_line}: Непарная скобка '{{' или '}}'")
        return

    game_screen = FloatLayout()
    with game_screen.canvas.before:
        Color(0.04, 0.04, 0.04, 1)
        bg = Rectangle(pos=game_screen.pos, size=game_screen.size)
    game_screen.bind(pos=lambda w, v: setattr(bg, "pos", v), size=lambda w, v: setattr(bg, "size", v))

    state = {"running": True, "timers": []}
    variables = {"touch.x": 0, "touch.y": 0}

    def close_scene(*args):
        state["running"] = False
        for ev in state["timers"]:
            ev.cancel()
        Window.unbind(on_key_down=on_key_down)
        if game_screen.parent:
            parent_layout.remove_widget(game_screen)

    root_box = BoxLayout(orientation="vertical")
    top_bar = BoxLayout(orientation="horizontal", size_hint_y=None, height=46, padding=4, spacing=8)
    with top_bar.canvas.before:
        Color(0.176, 0.176, 0.176, 1)
        tb_rect = Rectangle(pos=top_bar.pos, size=top_bar.size)
    top_bar.bind(pos=lambda w, v: setattr(tb_rect, "pos", v), size=lambda w, v: setattr(tb_rect, "size", v))

    btn_close = Button(text="Закрыть", size_hint_x=None, width=110, background_normal="",
                       background_color=(0.863, 0.208, 0.271, 1), bold=True)
    btn_close.bind(on_release=close_scene)
    top_bar.add_widget(btn_close)
    top_bar.add_widget(Label(text=f"{project_name} ({win_width}x{win_height})", font_size="13sp"))
    top_bar.add_widget(Label(text="paicod alpha_2027_1", color=(0.53, 0.53, 0.53, 1), font_size="11sp"))
    root_box.add_widget(top_bar)

    def handle_touch_down(px, py):
        if not state["running"]:
            return
        variables["touch.x"] = px
        variables["touch.y"] = py
        trigger_blocks(touch_down_handlers)

    def handle_touch_move(px, py):
        if not state["running"]:
            return
        variables["touch.x"] = px
        variables["touch.y"] = py
        trigger_blocks(touch_move_handlers)

    def handle_touch_up(px, py):
        if not state["running"]:
            return
        variables["touch.x"] = px
        variables["touch.y"] = py
        trigger_blocks(touch_up_handlers)

    p_canvas = PaicodCanvas(win_width, win_height, handle_touch_down, handle_touch_move, handle_touch_up)
    root_box.add_widget(p_canvas)
    game_screen.add_widget(root_box)
    parent_layout.add_widget(game_screen)

    def parse_random_args(inner):
        if "," in inner:
            parts = inner.split(",", 1)
            return parts[0].strip(), parts[1].strip()
        m = re.match(r"^\s*(-?[^-\s]+(?:\s*[\+\*\/]\s*-?[^-\s]+)*)\s*-\s*(.+?)\s*$", inner)
        if m:
            return m.group(1).strip(), m.group(2).strip()
        raise ValueError(f"Неверный формат random({inner})")

    def replace_randoms(text):
        def _repl(m):
            a_str, b_str = parse_random_args(m.group(1))
            a, b = int(eval_expr(a_str)), int(eval_expr(b_str))
            return str(random.randint(min(a, b), max(a, b)))
        return re.sub(r"random\(\s*([^\)]+?)\s*\)", _repl, text)

    def resolve_var(name):
        if name.endswith(".x"):
            obj_name = name[:-2]
            if obj_name in p_canvas.objects:
                return p_canvas.objects[obj_name]["x"]
        elif name.endswith(".y"):
            obj_name = name[:-2]
            if obj_name in p_canvas.objects:
                return p_canvas.objects[obj_name]["y"]
        return variables.get(name, 0)

    def resolve_name(raw_name):
        return re.sub(r"\{P_([\w\.]+)\}", lambda m: str(resolve_var(m.group(1))), raw_name)

    def eval_expr(expr_str):
        s = replace_randoms(str(expr_str))
        s = re.sub(r"P_([\w\{\}\.]+)", lambda m: str(resolve_var(m.group(1))), s)
        if re.match(r"^[\d\s\+\-\*\/\(\)\.]+$", s):
            return int(round(eval(s)))
        raise ValueError(f"Неверное выражение: {expr_str}")

    def check_collide(name_a, name_b):
        if name_a not in p_canvas.objects or name_b not in p_canvas.objects:
            raise ValueError(f"Объект '{name_a}' или '{name_b}' не найден")
        a, b = p_canvas.objects[name_a], p_canvas.objects[name_b]
        if a["type"] == "text" or b["type"] == "text":
            return False
        return (
            abs(a["x"] - b["x"]) * 2 < (a["width"] + b["width"])
            and abs(a["y"] - b["y"]) * 2 < (a["height"] + b["height"])
        )

    def eval_single_cond(cond_str):
        s = cond_str.strip()

        exists_m = re.match(r"^object\(([\w\{\}\.]+)\)_exists$", s)
        if exists_m:
            return resolve_name(exists_m.group(1)) in p_canvas.objects

        col_m = re.match(r"^object\(([\w\{\}\.]+)\)_collide\(([\w\{\}\.]+)\)$", s)
        if col_m:
            return check_collide(resolve_name(col_m.group(1)), resolve_name(col_m.group(2)))

        m = re.match(r"^(.+?)\s*(==|!=|<=|>=|<|>)\s*(.+)$", s)
        if not m:
            raise ValueError(f"Неверное условие: {cond_str}")
        left = eval_expr(m.group(1))
        op = m.group(2)
        right = eval_expr(m.group(3))
        if op == "==":
            return left == right
        if op == "!=":
            return left != right
        if op == "<":
            return left < right
        if op == ">":
            return left > right
        if op == "<=":
            return left <= right
        if op == ">=":
            return left >= right
        return False

    def eval_condition(cond_str):
        or_parts = re.split(r"\bor\b", cond_str)
        for or_part in or_parts:
            and_parts = re.split(r"\band\b", or_part)
            if all(eval_single_cond(p) for p in and_parts):
                return True
        return False

    def format_text(raw_txt):
        s = replace_randoms(raw_txt)
        return re.sub(r"P_([\w\.]+)", lambda m: str(resolve_var(m.group(1))), s)

    def stop_with_error(title, msg):
        close_scene()
        show_alert(title, msg)

    def run_sequence(cmds, block_pairs):
        active_loops = {}

        def step(index):
            if not state["running"] or index >= len(cmds):
                return
            line_num, line = cmds[index]

            try:
                # 1. Циклы repeat
                rep_match = re.match(r"^repeat\((.+)\)\s*\{$", line)
                if rep_match:
                    end_idx, _, _ = block_pairs[index]
                    count = eval_expr(rep_match.group(1))
                    if count <= 0:
                        step(end_idx + 1)
                        return
                    active_loops[index] = count
                    step(index + 1)
                    return

                # 2. Условия if
                if_match = re.match(r"^if\s*\((.+)\)\s*\{$", line)
                if if_match:
                    end_idx, _, else_idx = block_pairs[index]
                    if eval_condition(if_match.group(1)):
                        step(index + 1)
                    elif else_idx is not None:
                        step(else_idx + 1)
                    else:
                        step(end_idx + 1)
                    return

                # Переход на '} else {' после успешного выполнения ветки if
                if re.match(r"^\}\s*else\s*\{$", line):
                    end_idx = next(v[0] for v in block_pairs.values() if v[2] == index)
                    step(end_idx + 1)
                    return

                # Закрытие блока repeat или if/else
                if line == "}":
                    start_idx, (end_idx, b_type, _) = next(
                        (k, v) for k, v in block_pairs.items() if v[0] == index
                    )
                    if b_type == "repeat":
                        active_loops[start_idx] -= 1
                        if active_loops[start_idx] > 0:
                            step(start_idx + 1)
                        else:
                            del active_loops[start_idx]
                            step(index + 1)
                    else:
                        step(index + 1)
                    return

                # 3. Переменные
                var_match = re.match(r"^P_([\w\.]+)\s*=\s*(.+)$", line)
                if var_match:
                    v_name, expr = var_match.groups()
                    variables[v_name] = eval_expr(expr)
                    step(index + 1)
                    return

                # 4. Пауза
                wait_match = re.match(r"^wait\((\d+(?:\.\d+)?)\)$", line)
                if wait_match:
                    delay_sec = float(wait_match.group(1))
                    p_canvas.redraw()
                    ev = Clock.schedule_once(lambda dt: step(index + 1), delay_sec)
                    state["timers"].append(ev)
                    return

                # 5. Цвет фона
                bg_match = re.match(r"^project:\s*bg\(([^,]+),\s*([^,]+),\s*([^\)]+)\)$", line)
                if bg_match:
                    p_canvas.bg_rgb = tuple(eval_expr(c) for c in bg_match.groups())
                    p_canvas.redraw()
                    step(index + 1)
                    return

                # 6. Создание куба
                cube_match = re.match(
                    r"^create\.object\.cube:\(([\w\{\}\.]+)\)_x\(([^\)]+)\)\.[yу]\(([^\)]+)\)_\(([^,]+),\s*([^,]+),\s*([^\)]+)\)$",
                    line,
                )
                if cube_match:
                    name, x, y, r, g, b = cube_match.groups()
                    name = resolve_name(name)
                    if name in p_canvas.objects:
                        stop_with_error("Ошибка имени", f"Строка {line_num}: Объект '{name}' уже существует!")
                        return
                    p_canvas.objects[name] = {
                        "type": "cube", "x": eval_expr(x), "y": eval_expr(y),
                        "width": 50, "height": 50,
                        "color": (eval_expr(r), eval_expr(g), eval_expr(b)),
                        "wrap_thickness": 0, "wrap_color": (255, 255, 255),
                    }
                    p_canvas.redraw()
                    step(index + 1)
                    return

                # 7. Создание круга
                circle_match = re.match(
                    r"^create\.object\.circle:\(([\w\{\}\.]+)\)_x\(([^\)]+)\)\.[yу]\(([^\)]+)\)_r\(([^\)]+)\)_\(([^,]+),\s*([^,]+),\s*([^\)]+)\)$",
                    line,
                )
                if circle_match:
                    name, x, y, rad, r, g, b = circle_match.groups()
                    name = resolve_name(name)
                    if name in p_canvas.objects:
                        stop_with_error("Ошибка имени", f"Строка {line_num}: Объект '{name}' уже существует!")
                        return
                    diam = max(1, eval_expr(rad)) * 2
                    p_canvas.objects[name] = {
                        "type": "circle", "x": eval_expr(x), "y": eval_expr(y),
                        "width": diam, "height": diam,
                        "color": (eval_expr(r), eval_expr(g), eval_expr(b)),
                        "wrap_thickness": 0, "wrap_color": (255, 255, 255),
                    }
                    p_canvas.redraw()
                    step(index + 1)
                    return

                # 8. Цвет фигуры
                obj_color_match = re.match(r"^object\(([\w\{\}\.]+)\)_color\(([^,]+),\s*([^,]+),\s*([^\)]+)\)$", line)
                if obj_color_match:
                    name, r, g, b = obj_color_match.groups()
                    name = resolve_name(name)
                    if name not in p_canvas.objects or p_canvas.objects[name]["type"] not in ("cube", "circle"):
                        stop_with_error("Ошибка объекта", f"Строка {line_num}: Фигура '{name}' не найдена!")
                        return
                    p_canvas.objects[name]["color"] = (eval_expr(r), eval_expr(g), eval_expr(b))
                    p_canvas.redraw()
                    step(index + 1)
                    return

                # 9. Создание и изменение текста
                text_match = re.match(r"^create\.text\.\(([\w\{\}\.]+)\)_\((.*)\)_x\(([^\)]+)\)\.[yу]\(([^\)]+)\)$", line)
                if text_match:
                    name, content, x, y = text_match.groups()
                    name = resolve_name(name)
                    if name in p_canvas.objects:
                        stop_with_error("Ошибка имени", f"Строка {line_num}: Объект '{name}' уже существует!")
                        return
                    p_canvas.objects[name] = {
                        "type": "text", "text": format_text(content),
                        "x": eval_expr(x), "y": eval_expr(y), "color": (255, 255, 255),
                    }
                    p_canvas.redraw()
                    step(index + 1)
                    return

                text_set_match = re.match(r"^text\(([\w\{\}\.]+)\)_set\((.*)\)$", line)
                if text_set_match:
                    name, content = text_set_match.groups()
                    name = resolve_name(name)
                    if name not in p_canvas.objects or p_canvas.objects[name]["type"] != "text":
                        stop_with_error("Ошибка объекта", f"Строка {line_num}: Текст '{name}' не найден!")
                        return
                    p_canvas.objects[name]["text"] = format_text(content)
                    p_canvas.redraw()
                    step(index + 1)
                    return

                text_color_match = re.match(r"^text\(([\w\{\}\.]+)\)_color\(([^,]+),\s*([^,]+),\s*([^\)]+)\)$", line)
                if text_color_match:
                    name, r, g, b = text_color_match.groups()
                    name = resolve_name(name)
                    if name not in p_canvas.objects or p_canvas.objects[name]["type"] != "text":
                        stop_with_error("Ошибка объекта", f"Строка {line_num}: Текст '{name}' не найден!")
                        return
                    p_canvas.objects[name]["color"] = (eval_expr(r), eval_expr(g), eval_expr(b))
                    p_canvas.redraw()
                    step(index + 1)
                    return

                # 10. Размер, позиция и движение объекта
                size_match = re.match(r"^object\(([\w\{\}\.]+)\)_size\(x\(([^\)]+)\),\s*[yу]\(([^\)]+)\)\)$", line)
                if size_match:
                    name, w, h = size_match.groups()
                    name = resolve_name(name)
                    if name not in p_canvas.objects or p_canvas.objects[name]["type"] not in ("cube", "circle"):
                        stop_with_error("Ошибка объекта", f"Строка {line_num}: Фигура '{name}' не найдена!")
                        return
                    p_canvas.objects[name]["width"] = max(1, eval_expr(w))
                    p_canvas.objects[name]["height"] = max(1, eval_expr(h))
                    p_canvas.redraw()
                    step(index + 1)
                    return

                pos_match = re.match(r"^object\(([\w\{\}\.]+)\)_pos\(x\(([^\)]+)\),\s*[yу]\(([^\)]+)\)\)$", line)
                if pos_match:
                    name, x, y = pos_match.groups()
                    name = resolve_name(name)
                    if name not in p_canvas.objects:
                        stop_with_error("Ошибка объекта", f"Строка {line_num}: Объект '{name}' не найден!")
                        return
                    p_canvas.objects[name]["x"] = eval_expr(x)
                    p_canvas.objects[name]["y"] = eval_expr(y)
                    p_canvas.redraw()
                    step(index + 1)
                    return

                move_match = re.match(r"^object\(([\w\{\}\.]+)\)_move\((.+)\)$", line)
                if move_match:
                    name, args_str = move_match.groups()
                    name = resolve_name(name)
                    if name not in p_canvas.objects:
                        stop_with_error("Ошибка объекта", f"Строка {line_num}: Объект '{name}' не найден!")
                        return
                    args = args_str.strip()
                    both = re.match(r"^x\(([^\)]+)\)\s*,\s*[yу]\(([^\)]+)\)$", args)
                    only_x = re.match(r"^x\(([^\)]+)\)$", args)
                    only_y = re.match(r"^[yу]\(([^\)]+)\)$", args)
                    if both:
                        p_canvas.objects[name]["x"] += eval_expr(both.group(1))
                        p_canvas.objects[name]["y"] += eval_expr(both.group(2))
                    elif only_x:
                        p_canvas.objects[name]["x"] += eval_expr(only_x.group(1))
                    elif only_y:
                        p_canvas.objects[name]["y"] += eval_expr(only_y.group(1))
                    else:
                        stop_with_error("Синтаксическая ошибка", f"Ошибка move в строке {line_num}:\n{line}")
                        return
                    p_canvas.redraw()
                    step(index + 1)
                    return

                # 11. Обводка
                w_create = re.match(
                    r"^create\.wrapper_thickness\(([^\)]+)\)_color\(([^,]+),\s*([^,]+),\s*([^\)]+)\)_object\.name\(([\w\{\}\.]+)\)$",
                    line,
                )
                w_remove = re.match(r"^remove\.object_wrapper\.name\(([\w\{\}\.]+)\)$", line)
                w_color = re.match(
                    r"^wrapping_color\(([^,]+),\s*([^,]+),\s*([^\)]+)\)_object\.name\(([\w\{\}\.]+)\)$",
                    line,
                )
                w_thick = re.match(
                    r"^wrapping_thickness\(([^\)]+)\)_object\.name\(([\w\{\}\.]+)\)$", line
                )

                if w_create or w_remove or w_color or w_thick:
                    if w_create:
                        t, r, g, b, name = w_create.groups()
                    elif w_remove:
                        name = w_remove.group(1)
                    elif w_color:
                        r, g, b, name = w_color.groups()
                    else:
                        t, name = w_thick.groups()

                    name = resolve_name(name)

                    if name not in p_canvas.objects or p_canvas.objects[name]["type"] not in ("cube", "circle"):
                        stop_with_error("Ошибка объекта", f"Строка {line_num}: Фигура '{name}' не найдена!")
                        return

                    if w_create:
                        p_canvas.objects[name]["wrap_thickness"] = max(1, eval_expr(t))
                        p_canvas.objects[name]["wrap_color"] = (eval_expr(r), eval_expr(g), eval_expr(b))
                    elif w_remove:
                        p_canvas.objects[name]["wrap_thickness"] = 0
                    elif w_color:
                        p_canvas.objects[name]["wrap_color"] = (eval_expr(r), eval_expr(g), eval_expr(b))
                        if p_canvas.objects[name]["wrap_thickness"] == 0:
                            p_canvas.objects[name]["wrap_thickness"] = 2
                    else:
                        p_canvas.objects[name]["wrap_thickness"] = max(0, eval_expr(t))

                    p_canvas.redraw()
                    step(index + 1)
                    return

                # 12. Удаление фигур и текста
                rem_obj_match = re.match(r"^remove\.object\(([\w\{\}\.]+)\)$", line)
                if rem_obj_match:
                    name = resolve_name(rem_obj_match.group(1))
                    if name not in p_canvas.objects or p_canvas.objects[name]["type"] not in ("cube", "circle"):
                        stop_with_error("Ошибка объекта", f"Строка {line_num}: Фигура '{name}' не найдена!")
                        return
                    del p_canvas.objects[name]
                    p_canvas.redraw()
                    step(index + 1)
                    return

                rem_text_match = re.match(r"^remove\.text\(([\w\{\}\.]+)\)$", line)
                if rem_text_match:
                    name = resolve_name(rem_text_match.group(1))
                    if name not in p_canvas.objects or p_canvas.objects[name]["type"] != "text":
                        stop_with_error("Ошибка объекта", f"Строка {line_num}: Текст '{name}' не найден!")
                        return
                    del p_canvas.objects[name]
                    lbl = p_canvas.text_labels.pop(name, None)
                    if lbl and lbl.parent:
                        p_canvas.remove_widget(lbl)
                    p_canvas.redraw()
                    step(index + 1)
                    return

                stop_with_error("Синтаксическая ошибка", f"Ошибка в строке {line_num}:\n{line}")
            except Exception as e:
                stop_with_error("Ошибка вычисления", f"Строка {line_num}: {e}")

        step(0)

    def trigger_blocks(blocks_list):
        for blk in blocks_list:
            b_pairs, err = build_block_pairs(blk)
            if err:
                stop_with_error("Ошибка блока", f"Строка {err}: Ошибка скобок в событии")
                return
            run_sequence(blk, b_pairs)

    ru_to_en = {
        "ц": "w", "ы": "s", "ф": "a", "в": "d",
        "у": "e", "к": "r", "й": "q", "я": "z", "ч": "x", "с": "c",
    }
    def on_key_down(window, key, scancode, codepoint, modifier):
        if not state["running"]:
            return False
        pressed = (codepoint or "").lower()
        if not pressed:
            key_map = {273: "up", 274: "down", 276: "left", 275: "right", 32: "space", 13: "return"}
            pressed = key_map.get(key, "")
        pressed = ru_to_en.get(pressed, pressed)

        for k_name, blocks in key_handlers.items():
            if k_name.lower() == pressed:
                trigger_blocks(blocks)
        return True

    Window.bind(on_key_down=on_key_down)
    Clock.schedule_once(lambda dt: p_canvas.redraw(), 0.05)
    run_sequence(main_commands, main_blocks)
