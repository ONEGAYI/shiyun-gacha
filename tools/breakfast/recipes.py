"""共用餐单。网页、灯光、三维输出和印刷排版只在这里取菜名与次序。"""
from importlib import import_module
from typing import NamedTuple

from kitchen import Kitchen


class Recipe(NamedTuple):
    author: str
    slug: str
    name: str
    detail: str
    section: str


MENU = (
    Recipe("steamcook", "shaomai", "糯米烧卖", "荷叶薄皮，香菇糯米馅", "蒸笼点心"),
    Recipe("steamcook", "huajuan", "葱香花卷", "松软面卷，层层夹葱", "蒸笼点心"),
    Recipe("dimpling", "har_gow", "水晶虾饺", "半月褶皮，鲜虾透粉", "蒸笼点心"),
    Recipe("dimpling", "lava_bun", "奶黄流沙包", "金黄面皮，咸蛋黄流心", "蒸笼点心"),
    Recipe("cruller", "soy_cruller", "豆浆油条", "双股油条，蘸一口热豆浆", "街边早点"),
    Recipe("cruller", "scallion_pie", "葱油饼", "外圈焦香，饼心酥软", "街边早点"),
    Recipe("griddle", "jianbing", "煎饼果子", "摊鸡蛋，裹薄脆，撒葱花", "街边早点"),
    Recipe("griddle", "roujiamo", "肉夹馍", "白吉馍烤出焦圈，夹满肉馅", "街边早点"),
    Recipe("noodler", "hot_noodles", "热干面", "芝麻酱拌面，配脆萝卜丁", "热汤粥面"),
    Recipe("noodler", "wontons", "鲜肉小馄饨", "薄皮肉馅，紫菜蛋皮汤", "热汤粥面"),
    Recipe("potage", "congee", "皮蛋瘦肉粥", "绵粥裹肉丝，皮蛋切角", "热汤粥面"),
    Recipe("potage", "hulatang", "胡辣汤", "面筋、木耳、花生与胡椒香", "热汤粥面"),
    Recipe("picnic", "rice_roll", "粢饭团", "糯米裹油条，咸香肉松", "家常快手"),
    Recipe("picnic", "sandwich", "鸡蛋三明治", "鸡蛋、生菜与番茄叠进吐司", "家常快手"),
    Recipe("daylight", "corn_yam", "玉米红薯", "甜玉米，掰开的橘瓤红薯", "家常快手"),
    Recipe("daylight", "yogurt", "鲜果燕麦酸奶杯", "草莓、蓝莓、香蕉与燕麦", "家常快手"),
    Recipe("native_dishes", "buns", "鲜肉包", "三只手捏小包，软面收褶", "招牌返场"),
    Recipe("native_dishes", "custard", "水蒸蛋", "肉末浇心，酱香嫩滑", "招牌返场"),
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
