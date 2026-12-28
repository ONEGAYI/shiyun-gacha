"""《一匙载舟》V22.3：从一声瓷响划进桥洞，再沿同一条余音回桌。"""
from pathlib import Path
import sys

from tools.field_audio import Session, pcm, publish

# 与 A 版制片脚本同一导入入口，共用原来的配乐和让位曲线。
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compose


def river():
    s = Session(compose.DURATION)
    play = s.play
    # 林岸近水。只推近两次真水花，进拱以后留下短的石壁回声。
    play('river', (.07,.07,4.73), 0, -21.3, .975, (.02,-.16), (.26,.91))
    play('runner', (.013,.1873,.496), 1.13, -16.5, .48, (.30,-.42), (.29,.40))
    play('porcelain', (.804,.8386,1.016), .75, -3.5, .55, .11)
    play('stroke', (.025,.23,.466), 1.54, -9.8, .63, (-.48,.04), (.077,.09))
    play('dip', (.01,.1105,.41), 2.58, -10, .74, (.49,-.16), (.047,.12))
    play('river', (3.51,3.9743,4.32), 3.72, -13.8, .65, (.35,-.29), (.30,.24))
    play('river', (.28,.49,.69), 3.69, -14.8, .31, (.27,-.48), (.48,.44))
    play('bead', (.237,.3416,.65), 3.778, -10.5, .83, -.27)
    s.reflect(3.50,4.17, ((57,.47),(103,.31),(165,.18),(229,.10)))
    play('stroke', (.132,.23,.481), 4.275, -11.3, 1.01, (.31,-.25), (.073,.12))
    play('runner', (.020,.1873,.568), 4.57, -18.2, .45, (.56,-.52), (.21,.65))
    # 船回到匙心，水声就此停止。桌面的滑动有起止，不用整段风声带入食器。
    play('porcelain', (1.055,1.0845,1.21), 4.69, -5.2, .53, -.17)
    play('runner', (.012,.1873,.584), 6.58, -16, .78, (.32,.03), (.122,.14))
    play('board', (.027,.0735,.217), compose.LAND, -6.4, .72)
    play('porcelain', (.524,.5562,.715), compose.LAND+.035, -9.2, .51, -.18)
    play('board', (.462,.4948,.58), 7.034, -19, 1.02, .23)
    # 朱砂落印只应一下，使用另一段木头扣响，等笛声唱完。
    play('board', (.68,.7562,.897), 7.55, -9, .83, -.04)
    s.reflect(4.60,4.94, ((36,.23),(82,.12),(145,.047)))
    s.reflect(.66,7.79, ((17,.082),(33,.049),(54,.024)))
    return s.bus.astype('f')


def stems():
    mix = compose.soundtrack(river())
    return pcm(mix['music']), pcm(mix['effects'])


if __name__ == '__main__':
    publish('V22.3', compose.W, compose.H, compose.FPS, compose.TOTAL, stems)
