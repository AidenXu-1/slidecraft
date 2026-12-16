"""Place short labels and their connections on a paper-white diagram."""
from collections import Counter
from html import escape
from math import atan2, cos, degrees, pi, sin

from course_pages import balance_attr, line_count, words
from flow_diagram import action, arrow, frame, hit, route, split, text, units


LAYOUT_ID = 'relationship-diagram'
NAME = '关系图'
USE_WHEN = '用连线展示层级归属、分支去向或回到起点的反馈'
RULE = '层级与多层分支自上而下。单次判断从左向右读条件与动作，闭环围绕目标顺时针读。点选动作突出对应路径。'
EXAMPLE = {
    '标题': '反馈循环的主题',
    '关系': '闭环',
    '目标': '改进目标',
    '节点': [
        {'标识': 'start', '标题': '起始动作'},
        {'标识': 'feedback', '标题': '反馈内容'},
        {'标识': 'revise', '标题': '调整方法'},
        {'标识': 'check', '标题': '复查标准'},
    ],
    '连线': [
        {'从': 'start', '到': 'feedback'},
        {'从': 'feedback', '到': 'revise'},
        {'从': 'revise', '到': 'check'},
        {'从': 'check', '到': 'start'},
    ],
}

BOARD_WIDTH = 1480
BOARD_HEIGHT = 610
NODE_HEIGHT = 142


def tree_layers(nodes, connections, relation):
    children = {node: [] for node in nodes}
    parents = Counter(target for _, target in connections)
    roots = [node for node in nodes if not parents[node]]
    if len(roots) != 1 or any(count > 1 for count in parents.values()):
        raise ValueError('层级或分支需要一个起点，每个下级只能直接连到一个上级')
    for source, target in connections:
        children[source].append(target)
    if relation == '分支' and not any(len(branch) > 1 for branch in children.values()):
        raise ValueError('分支图至少有一个节点指向两个去向，只有先后顺序时可用阶段路线')
    layers = [roots]
    while next_layer := [child for node in layers[-1] for child in children[node]]:
        layers.append(next_layer)
    if sum(map(len, layers)) != len(nodes):
        raise ValueError('层级或分支中的节点都应能从起点沿连线读到')
    if len(layers) > 3 or max(map(len, layers)) > 4:
        raise ValueError('一页关系图最多三层、每层最多四项，可按分组拆开讲')
    return layers


def cycle_order(nodes, connections):
    following = dict(connections)
    if len(following) != len(nodes) or len({target for _, target in connections}) != len(nodes):
        raise ValueError('闭环需要每个节点各接收一条连线，并各发出一条连线')
    order = [next(iter(nodes))]
    for _ in range(len(nodes) - 1):
        order.append(following[order[-1]])
    if len(set(order)) != len(nodes) or following[order[-1]] != order[0]:
        raise ValueError('闭环中的所有节点应沿同一条路线回到起点')
    return order


def validate(row):
    relation = words(row.get('关系'), '关系')
    if relation not in ('层级', '分支', '闭环'):
        raise ValueError('关系图可填写「层级」「分支」或「闭环」')
    title = words(row.get('标题'), '标题')
    note = words(row.get('说明'), '说明', required=False)
    if line_count(title, 20) > 2 or line_count(note, 38) > 2:
        raise ValueError('关系图的页标题和说明应各在两行内')

    entries = row.get('节点')
    minimum, maximum = (3, 6) if relation == '闭环' else (2, 8)
    if not isinstance(entries, list) or not minimum <= len(entries) <= maximum:
        raise ValueError(f'「{relation}」关系图需要 {minimum}～{maximum} 个节点')
    nodes = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) - {'标识', '标题', '说明'}:
            raise ValueError('每个节点填写标识、标题，可加短说明')
        key = words(entry.get('标识'), '节点标识')
        name = words(entry.get('标题'), '节点标题')
        detail = words(entry.get('说明'), '节点说明', required=False)
        if key in nodes:
            raise ValueError(f'节点标识重复：{key}')
        heading_lines = line_count(name, 7)
        detail_lines = line_count(detail, 9)
        if heading_lines > 2 or detail_lines > 2 or heading_lines + detail_lines > 3:
            raise ValueError(f'缩短节点「{name}」的文字，再把细节放在说明页')
        nodes[key] = {'标识': key, '标题': name, **({'说明': detail} if detail else {})}

    links = row.get('连线')
    expected = len(nodes) if relation == '闭环' else len(nodes) - 1
    if not isinstance(links, list) or len(links) != expected:
        raise ValueError(f'{len(nodes)} 个「{relation}」节点应填写 {expected} 条连线')
    connections = []
    for link in links:
        if not isinstance(link, dict) or set(link) != {'从', '到'}:
            raise ValueError('每条连线填写「从」和「到」，使用对应节点的标识')
        source, target = words(link['从'], '起点'), words(link['到'], '终点')
        if source not in nodes or target not in nodes or source == target:
            raise ValueError(f'请检查连线的两个节点：{source} → {target}')
        connections.append((source, target))
    if len(set(connections)) != len(connections):
        raise ValueError('连线有重复')
    if relation == '闭环':
        cycle_order(nodes, connections)
    else:
        tree_layers(nodes, connections, relation)

    result = dict(row, 标题=title, 关系=relation, 节点=list(nodes.values()),
                  连线=[{'从': source, '到': target} for source, target in connections])
    if '目标' in row:
        goal = words(row['目标'], '目标')
        if relation != '闭环' or line_count(goal, 10) > 1:
            raise ValueError('中心目标用于闭环图，请写成十字以内的短语')
        result['目标'] = goal
    if '说明' in result:
        result['说明'] = note
    return result


def arrowhead(x, y, unit_x, unit_y):
    left_x = x - 16 * unit_x - 7 * unit_y
    left_y = y - 16 * unit_y + 7 * unit_x
    right_x = x - 16 * unit_x + 7 * unit_y
    right_y = y - 16 * unit_y - 7 * unit_x
    return f'M {left_x:.1f} {left_y:.1f} L {x:.1f} {y:.1f} L {right_x:.1f} {right_y:.1f}'


def tree_path(start, end, directed):
    x0, y0 = start
    x1, y1 = end
    y0 += NODE_HEIGHT / 2 + 3
    y1 -= NODE_HEIGHT / 2 + 5
    bend = (y0 + y1) / 2
    path = f'M {x0:.1f} {y0:.1f} C {x0:.1f} {bend:.1f}, {x1:.1f} {bend:.1f}, {x1:.1f} {y1:.1f}'
    return path + (' ' + arrowhead(x1, y1, 0, 1) if directed else '')


def lines_for(value, width, size):
    if not value:
        return [], size
    lines = split(value, width, size * .74)
    return lines, min(size, int(width / max(1, max(map(units, lines)))))


def block(lines, x, y, size, cls, anchor='middle'):
    return ''.join(text(line, x, y + ((i - (len(lines)-1)/2)*1.48 + .35)*size, cls, anchor, size)
                   for i, line in enumerate(lines))


def node_text(entry, x, y, width, root=False):
    """Preserve a supplied note without requiring one in a short flow."""
    note = entry.get('说明', '')
    labels, size = lines_for(entry['标题'], width, 44 if note else (52 if root else 54))
    notes, small = lines_for(note, width, 29 if root else 31)
    title_h = size * (1.2 + 1.48*(len(labels)-1))
    note_h = small * (1.2 + 1.48*(len(notes)-1)) if notes else 0
    gap = 13 if note else 0
    content = block(labels, x, y-(note_h+gap)/2, size, 'origin' if root else 'label')
    content += block(notes, x, y+(title_h+gap)/2, small, 'origin-note' if root else 'detail')
    return content, title_h + note_h + gap


def branch(heading, root, leaves):
    count = len(leaves)
    gap = 182 if count == 4 else 216 if count == 3 else 262
    origin, height = node_text(root, 317, 618, 318, root=True)
    height = max(144, height + 40)
    parts = [f'<rect fill="var(--ink)" x="142" y="{618-height/2:g}" width="350" height="{height:g}" rx="9"/>', origin]
    # Older briefs store the condition in the outcome's note.
    longest = max(units(e.get('说明', '')) for e in leaves)
    detailed = longest > 6
    point, start, end, output = (685, 730, 1180, 1390) if detailed else (759, 813, 1102, 1370)
    if not longest:
        output = 1080
    for i, entry in enumerate(leaves):
        condition, name = entry.get('说明', ''), entry['标题']
        y = 618 + (i-(count-1)/2)*gap
        d = f'M492 618 C615 618 615 {y:g} {point} {y:g}' if y != 618 else f'M492 618 H{point}'
        contents = hit(point-20, y-76, 1810-point, 152)
        if condition:
            contents += route(d) + f'<circle class="pin" cx="{point}" cy="{y:g}" r="9"/>'
            lines, size = lines_for(condition, end-start-32, 48)
            contents += block(lines, start, y, size, 'condition', 'start')
            contents += arrow(f'M{end} {y:g} H{output-60}', output-60, y)
        else:
            contents += arrow(d + f' H{output-60}', output-60, y)
        lines, size = lines_for(name, (408 if longest else 650), 54)
        contents += block(lines, output, y, size, 'label', 'start')
        parts.append(action('，'.join(filter(None, (condition, name))), i == 0, contents))
    return frame('branch', heading, ''.join(parts), '条件分支')


def loop(heading, ordered, goal):
    # Stop each arc just outside the neighbouring label. The same ellipse works for 3–6 stops.
    rx, ry = 585, 282
    def point(t):
        return 960 + rx*sin(t), 626 - ry*cos(t)

    def boundary(t, step, w, h):
        x, y = point(t)
        u = t
        while abs(point(u)[0]-x) < w/2 and abs(point(u)[1]-y) < h/2:
            u += step
        return u

    parts = []
    if goal:
        size = min(88, int(604 / units(goal)))
        parts.append(text(goal, 962, 626 + .35*size, 'goal', size=size))
    stops = []
    for i, entry in enumerate(ordered):
        t = 2*pi*i/len(ordered)
        x, y = point(t)
        content, height = node_text(entry, x, y, 350)
        width = min(350, max(264, units(entry['标题'])*54, units(entry.get('说明',''))*31))
        start = boundary(t, -.01, width+78, height+59)
        end = boundary(t, .01, width+78, height+59)
        label = '，'.join(filter(None, (entry['标题'], entry.get('说明'))))
        stops.append((start, end, label, hit(x-width/2-16, y-height/2-18, width+32, height+36)+content))
    for i, (start, _, label, content) in enumerate(stops):
        x, y = point(stops[i-1][1])
        tx, ty = point(start)
        direction = degrees(atan2(ry*sin(start), rx*cos(start)))
        arc = f'M{x:.1f} {y:.1f} A{rx} {ry} 0 0 1 {tx:.1f} {ty:.1f}'
        parts.append(action(label, i == 0, arrow(arc, tx, ty, direction, 1.1) + content))
    return frame('loop', heading, ''.join(parts), '反馈闭环')


def body(row, heading):
    nodes = {entry['标识']: entry for entry in row['节点']}
    connections = [(edge['从'], edge['到']) for edge in row['连线']]
    relation = row['关系']
    if relation == '闭环':
        ordered = [nodes[k] for k in cycle_order(nodes, connections)]
        return loop(heading, ordered, row.get('目标', ''))
    layers = tree_layers(nodes, connections, relation)
    if relation == '分支' and len(layers) == 2:
        return branch(heading, nodes[layers[0][0]], [nodes[k] for k in layers[1]])

    spacing = 218 if len(layers) == 3 else 265
    points = {node: ((index + .5) * BOARD_WIDTH / len(layer),
                     BOARD_HEIGHT / 2 + (depth - (len(layers) - 1) / 2) * spacing)
              for depth, layer in enumerate(layers) for index, node in enumerate(layer)}
    paths = [tree_path(points[source], points[target], relation == '分支') for source, target in connections]
    wires = ''.join(f'<path d="{path}"/>' for path in paths)
    links = ''.join(f'<li>{escape(nodes[source]["标题"])} → {escape(nodes[target]["标题"])}</li>'
                    for source, target in connections)
    cards = []
    for node, (x, y) in points.items():
        entry = nodes[node]
        placement = f'left:{x:.1f}px;top:{y:.1f}px'
        detail = entry.get('说明', '')
        note = f'<p data-measure{balance_attr(detail, 10)}>{escape(detail)}</p>' if detail else ''
        cards.append(f'<div class="relationship-node" style="{placement}">'
                     f'<h2 data-measure>{escape(entry["标题"])}</h2>{note}</div>')
    return (f'<div class="adaptive-page relationship-page">{heading}'
            f'<div class="adaptive-main relationship-board" role="group" aria-label="{relation}关系图">'
            f'<svg viewBox="0 0 {BOARD_WIDTH} {BOARD_HEIGHT}" class="relationship-wires" aria-hidden="true">'
            f'{wires}</svg>' + ''.join(cards) + f'<ul class="sr-only" aria-label="节点连线">{links}</ul></div></div>')
