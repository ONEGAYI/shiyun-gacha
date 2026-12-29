"""只在显式请求时替换设备；不改变采样、通道和合成效果。"""
import os


def cpu_requested():
    value = os.environ.get('SHIYUN_RENDER_DEVICE', '').strip().upper()
    if value not in ('', 'CPU'):
        raise ValueError('SHIYUN_RENDER_DEVICE 仅支持 CPU；使用原设备请取消设置')
    return value == 'CPU'


def set_cpu(scene):
    # .blend 可以同时保存 CPU 追光、OptiX 降噪和 GPU 合成；三个开关互相独立。
    scene.cycles.device = 'CPU'
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.denoising_use_gpu = False
    scene.render.compositor_device = 'CPU'
    print('CYCLES CPU / OpenImageDenoise / CPU 合成', flush=True)
