from django import template

register = template.Library()


@register.filter(name="sum_col")          # другое имя
def sum_col(items, field_name="cnt"):     # можно дать default
    return sum(item.get(field_name, 0) for item in items)
