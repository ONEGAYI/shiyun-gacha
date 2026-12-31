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
    Recipe("pork_wok", "pepper_pork", "青椒肉丝"),
    Recipe("pork_wok", "farmhouse_pork", "农家小炒肉"),
    Recipe("pork_wok", "yuxiang_pork", "鱼香肉丝"),
    Recipe("glazed_meats", "sweet_sour_pork", "糖醋里脊"),
    Recipe("glazed_meats", "braised_ribs", "红烧排骨"),
    Recipe("glazed_meats", "cola_wings", "可乐鸡翅"),
    Recipe("wok_favorites", "kung_pao_chicken", "宫保鸡丁"),
    Recipe("wok_favorites", "braised_prawns", "油焖大虾"),
    Recipe("wok_favorites", "tomato_eggs", "番茄炒蛋"),
    Recipe("simmered_dishes", "potato_beef", "土豆炖牛腩"),
    Recipe("simmered_dishes", "pickled_fish", "酸菜鱼"),
    Recipe("simmered_dishes", "seaweed_egg_soup", "紫菜蛋花汤"),
    Recipe("garden_wok", "mapo_tofu", "麻婆豆腐"),
    Recipe("garden_wok", "minced_pork_eggplant", "肉末茄子"),
    Recipe("garden_wok", "sour_spicy_potato", "酸辣土豆丝"),
    Recipe("rice_bowls", "egg_fried_rice", "蛋炒饭"),
    Recipe("rice_bowls", "yangzhou_fried_rice", "扬州炒饭"),
    Recipe("rice_bowls", "sausage_fried_rice", "腊肠炒饭"),
    Recipe("rice_bowls", "steamed_rice", "白米饭"),
    Recipe("rice_noodles", "beef_chow_fun", "干炒牛河"),
    Recipe("rice_noodles", "pork_rice_noodles", "肉丝炒米粉"),
    Recipe("chow_mein", "egg_chow_mein", "鸡蛋炒面"),
    Recipe("chow_mein", "pork_chow_mein", "肉丝炒面"),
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
