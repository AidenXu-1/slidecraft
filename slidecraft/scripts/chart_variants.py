"""Interactive views of the same category and series data used for standard charts."""
from course_pages import words

# Number of categories, number of series. The shape of the input alone does not
# tell us whether the author wants a comparison, a fraction, or a composition.
LIMITS = {
    '前后对照': ((1, 5), (2, 2)),
    '百格占比': ((1, 3), (2, 2)),
    '分组走势': ((2, 6), (2, 3)),
    '构成对比': ((1, 3), (2, 4)),
}


def validate(row, labels, series, units):
    kind = row['图形']
    words(row.get('标题'), '图表标题')
    if words(row.get('说明'), '说明', required=False):
        raise ValueError(f'{kind}只排主标题，请将必要的统计口径写进标题或系列名')
    if row.get('手写尾题') and kind != '前后对照':
        raise ValueError(f'{kind}只排主标题，请去掉手写尾题')
    if row.get('数值标签') is False:
        raise ValueError(f'{kind}需要保留读数，请去掉「数值标签」或设置为 true')
    for field, size, (low, high) in zip(('类别', '系列'), (len(labels), len(series)), LIMITS[kind]):
        if not low <= size <= high:
            capacity = str(low) if low == high else f'{low}～{high}'
            raise ValueError(f'{kind}需要 {capacity} 个{field}，当前有 {size} 个，请核对数据或改用表格')
    if len(set(units)) != 1:
        raise ValueError(f'{kind}各组应使用同一单位，单位不同时可改用表格')
    unit = units[0]
    if kind == '百格占比':
        if unit in ('%', '％'):
            raise ValueError('百格占比填写实际数量和总量，单位写数量单位或留空')
        for label, numerator, total in zip(labels, series[0][1], series[1][1]):
            if (numerator != numerator.to_integral_value() or total != total.to_integral_value()
                    or total <= 0 or not 0 <= numerator <= total):
                raise ValueError(f'「{label}」需要正整数总量，目标数量为 0 至总量之间的整数')
    elif kind == '构成对比':
        if unit not in ('', '%', '％'):
            raise ValueError('构成对比使用百分比，单位填 %')
        row['单位'] = '%'
        by_group = zip(*(values for _, values in series))
        for label, values in zip(labels, by_group):
            if min(values) < 0 or sum(values) != 100:
                raise ValueError(f'「{label}」各组成项不能为负，占比之和须为 100%')


def payload(row):
    unit = words(row.get('单位'), '单位', required=False)
    return dict(kind=row['图形'], labels=row['类别'], unit='%' if unit == '％' else unit,
                series=[dict(name=s['名称'], values=s['数值']) for s in row['系列']])


def examples():
    def example(kind, title, labels, series, **fields):
        return dict(版式='data-chart', 图形=kind, 标题=title, 类别=labels,
                    系列=[dict(名称=name, 数值=values) for name, values in series], **fields)

    return {
        '前后对照': example('前后对照', '两期指标对比标题', ['对比对象'+n for n in '一二三四五'],
                        [('第一期', [32, 51, 25, 58, 48]), ('第二期', [64, 71, 39, 65, 37])],
                        单位='%', 手写尾题='Before and After'),
        '百格占比': example('百格占比', '核心占比标题', ['分组一', '分组二', '分组三'],
                        [('目标人数', [74, 116, 144]), ('总人数', [200, 200, 200])]),
        '分组走势': example('分组走势', '各组趋势对照标题', [f'{i}期' for i in range(1, 7)],
                        [('观察组一', [23, 38, 34, 54, 65, 82]), ('观察组二', [36, 46, 68, 59, 43, 28]),
                         ('观察组三', [56, 43, 51, 37, 59, 51])], 单位='%'),
        '构成对比': example('构成对比', '各组构成对比标题', ['比较对象一', '比较对象二', '比较对象三'],
                        [('组成项一', [56, 42, 29]), ('组成项二', [28, 36, 39]), ('组成项三', [16, 22, 32])],
                        单位='%'),
    }
