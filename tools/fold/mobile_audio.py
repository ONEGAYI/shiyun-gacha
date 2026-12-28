"""V30.4 折夜成席：月归灯下连奏版与实录、月印设计声，独立于空景生成。"""
import argparse
from pathlib import Path

from tools.fold import legato
from tools.fold.score import COUNT, FPS
from tools.meal_audio import RATE, encode, soundtrack


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    encode(args.output, soundtrack(*legato.stems(), COUNT * RATE // FPS))
