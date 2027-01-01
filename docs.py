from kivy.graphics import Color, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView


def open_docs_screen(parent_layout):
    docs_screen = FloatLayout()
    with docs_screen.canvas.before:
        Color(0.118, 0.118, 0.118, 1)
        bg = Rectangle(pos=docs_screen.pos, size=docs_screen.size)
    docs_screen.bind(
        pos=lambda w, v: setattr(bg, "pos", v),
        size=lambda w, v: setattr(bg, "size", v),
    )

    layout = BoxLayout(orientation="vertical")

    top = BoxLayout(
        orientation="horizontal", size_hint_y=None, height=48, padding=4, spacing=8
    )
    with top.canvas.before:
        Color(0.176, 0.176, 0.176, 1)
        tb = Rectangle(pos=top.pos, size=top.size)
    top.bind(
        pos=lambda w, v: setattr(tb, "pos", v),
        size=lambda w, v: setattr(tb, "size", v),
    )

    btn_close = Button(
        text="Закрыть",
        size_hint_x=None,
        width=110,
        background_normal="",
        background_color=(0.863, 0.208, 0.271, 1),
        bold=True,
    )
    btn_close.bind(on_release=lambda x: parent_layout.remove_widget(docs_screen))

    top.add_widget(btn_close)
    top.add_widget(Label(text="Документация paicod", bold=True))
    top.add_widget(
        Label(text="paicod alpha_2027_1", color=(0.53, 0.53, 0.53, 1), font_size="11sp")
    )
    layout.add_widget(top)

    guide_text = """=== ОСНОВЫ ЯЗЫКА PAICOD ===

1. НАЗВАНИЕ, ОКНО И ФОН
Настрой параметры своей игры в самом начале кода:
project(имя_проекта.qaz)
project:window(ширина, высота)
project:bg(R, G, B)

Система координат:
• Центр экрана — это x0, y0
• X вправо (+), влево (-)
• Y вниз (-), вверх (+)
• Цвета задаются тремя числами от 0 до 255 (Красный, Зелёный, Синий)

2. ПЕРЕМЕННЫЕ И РАНДОМ
Все переменные должны начинаться с префикса P_
P_score = 0
P_score = P_score + 1
P_x = random(-120, 120)
P_num = random(1 - 10)

У каждого объекта автоматически есть переменные его координат:
P_имя.x — координата объекта по X
P_имя.y — координата объекта по Y

3. СОЗДАНИЕ ФИГУР (КУБ И КРУГ)
create.object.cube:(имя)_x(X).y(Y)_(R, G, B)
create.object.circle:(имя)_x(X).y(Y)_r(радиус)_(R, G, B)

Пример:
create.object.cube:(hero)_x(0).y(-100)_(50, 200, 100)
create.object.circle:(ball)_x(0).y(0)_r(15)_(255, 255, 255)

4. ИЗМЕНЕНИЕ ЦВЕТА И РАЗМЕРА ФИГУР
object(имя)_color(R, G, B)
object(имя)_size(x(ширина), y(высота))

Пример:
object(hero)_size(x(60), y(60))
object(hero)_color(255, 50, 50)

5. СОЗДАНИЕ И УПРАВЛЕНИЕ ТЕКСТОМ
create.text.(имя)_(текст)_x(X).y(Y)
text(имя)_set(Новый текст: P_score)
text(имя)_color(R, G, B)

6. ДВИЖЕНИЕ И ПОЗИЦИЯ ОБЪЕКТА
object(имя)_move(x(10), y(-5)) — сдвинуть относительно текущего места
object(имя)_pos(x(0), y(100)) — мгновенно телепортировать в точку

7. ПАУЗА, ЦИКЛЫ И УСЛОВИЯ
wait(0.2) — пауза в секундах
repeat(10) {
  object(имя)_move(x(5))
  wait(0.1)
}

Условия сравнения (==, !=, >, <, >=, <=) и логика (and, or):
if (P_score >= 10) {
  text(title)_set(Победа!)
}
if (P_x > 0 and P_y > 0) {
  object(hero)_color(0, 255, 0)
}

8. СОБЫТИЯ КАСАНИЯ И СТОЛКНОВЕНИЯ
Код внутри этих блоков срабатывает при нажатии на экран:
on.touch.down {
  object(cursor)_pos(x(P_touch.x), y(P_touch.y))
}
on.touch.move {
  object(hero)_pos(x(P_touch.x), y(P_touch.y))
}
on.touch.up {
  text(status)_set(Палец отпущен)
}

Проверка пересечения двух фигур:
if (object(hero)_collide(coin)) {
  P_score = P_score + 1
  object(coin)_pos(x(999), y(999))
}

9. ОБВОДКА ФИГУР (РАМКА)
create.wrapper_thickness(толщина)_color(R, G, B)_object.name(имя)
wrapping_color(R, G, B)_object.name(имя)
wrapping_thickness(толщина)_object.name(имя)
remove.object_wrapper.name(имя)

10. ДИНАМИЧЕСКИЕ ИМЕНА ОБЪЕКТОВ (СПИСКИ ЧЕРЕЗ ПЕРЕМЕННЫЕ)
Вместо написания десятков одинаковых строк кода можно подставлять числовую переменную прямо в имя фигуры через фигурные скобки {P_имя}.

Как это работает:
Если P_i = 3, то запись w{P_i} превратится в имя w3.

Где можно использовать:
• Создание группы объектов в цикле:
P_i = 1
repeat(10) {
  create.object.circle:(enemy{P_i})_x(P_i * 20).y(0)_r(10)_(255, 0, 0)
  P_i = P_i + 1
}

• Управление объектом по его номеру (позиция, размер, обводка):
object(enemy{P_i})_pos(x(0), y(100))
object(enemy{P_i})_size(x(40), y(40))
create.wrapper_thickness(3)_color(255, 215, 0)_object.name(enemy{P_i})

• Проверка столкновений в цикле:
if (object(player)_collide(enemy{P_i})) {
  object(enemy{P_i})_pos(x(999), y(999))
}

Важные правила:
• Внутри скобок пишется только переменная с префиксом P_ (например, {P_i} или {P_sel}).
• Математику внутри скобок делать нельзя: вместо w{P_i + 1} сначала посчитай P_next = P_i + 1, а затем напиши w{P_next}.

11. УДАЛЕНИЕ ОБЪЕКТОВ И ПРОВЕРКА СУЩЕСТВОВАНИЯ
Полностью удалить фигуру или текст со сцены можно командами:
remove.object(имя) — удалить куб или круг
remove.text(имя) — удалить текстовую надпись

Проверка, существует ли объект (чтобы избежать ошибки после удаления):
if (object(coin)_exists) {
  if (object(hero)_collide(coin)) {
    remove.object(coin)
  }
}

Поддерживаются и динамические имена:
remove.object(enemy{P_i})
if (object(enemy{P_i})_exists) {
  object(enemy{P_i})_move(y(-5))
}

"""

    scroll = ScrollView()
    lbl = Label(
        text=guide_text,
        font_size="14sp",
        halign="left",
        valign="top",
        size_hint_y=None,
        padding=(14, 14),
    )
    lbl.bind(width=lambda w, v: setattr(w, "text_size", (v, None)))
    lbl.bind(texture_size=lambda w, s: setattr(w, "height", s[1]))
    scroll.add_widget(lbl)
    layout.add_widget(scroll)

    docs_screen.add_widget(layout)
    parent_layout.add_widget(docs_screen)
