"""手机食器的配方入口与题字，餐品身份及筛选信息见 art/pack/catalog.json。"""
from importlib import import_module
from typing import NamedTuple

from kitchen import Kitchen


class Recipe(NamedTuple):
    author: str
    slug: str
    name: str


# 茶叶蛋、单杯豆浆和红烧肉饭另有制作入口。
MENU = (
    Recipe("steamcook", "shaomai", "糯米烧卖"),
    Recipe("steamcook", "huajuan", "葱香花卷"),
    Recipe("dimpling", "har_gow", "水晶虾饺"),
    Recipe("dimpling", "lava_bun", "奶黄流沙包"),
    Recipe("cruller", "soy_cruller", "豆浆油条"),
    Recipe("cruller", "scallion_pie", "葱油饼"),
    Recipe("griddle", "jianbing", "煎饼果子"),
    Recipe("griddle", "roujiamo", "肉夹馍"),
    Recipe("noodler", "hot_noodles", "热干面"),
    Recipe("noodler", "wontons", "鲜肉小馄饨"),
    Recipe("potage", "congee", "皮蛋瘦肉粥"),
    Recipe("potage", "hulatang", "胡辣汤"),
    Recipe("picnic", "rice_roll", "粢饭团"),
    Recipe("picnic", "sandwich", "鸡蛋三明治"),
    Recipe("daylight", "corn_yam", "玉米红薯"),
    Recipe("daylight", "yogurt", "鲜果燕麦酸奶杯"),
    Recipe("native_dishes", "buns", "鲜肉包"),
    Recipe("native_dishes", "custard", "水蒸蛋"),
    Recipe("coffee", "coffee", "咖啡"),
    Recipe("fried_meat_pie", "fried_meat_pie", "炸肉饼"),
    Recipe("kao_leng_mian", "kao_leng_mian", "烤冷面"),
    Recipe("cheung_fun", "cheung_fun", "肠粉"),
)


def dish(recipe, native=None):
    k = Kitchen()
    build = getattr(import_module(recipe.author),recipe.slug)
    if recipe.author == "native_dishes":
        build(k,native)
    else:
        build(k)
    k.validate()
    return k
