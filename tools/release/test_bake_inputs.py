"""用 Gradle 离线检查美术任务的增量输入，不加载 Android 插件或执行渲染。"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
WRAPPER = ROOT / ('gradlew.bat' if os.name == 'nt' else 'gradlew')
CHECK = """
// 只替代宿主的源集挂载点；输入取自生产任务，由 Gradle 解析。
def mount = [srcDir: { ignored -> }]
def folders = [assets: mount, res: mount]
ext.android = [sourceSets: [main: folders, probe: folders, animatic: folders]]
tasks.register('preBuild')
['art', 'animatic', 'dinner', 'lunch'].each { script ->
    apply from: new File(project.property('sourceDir'), script + '.gradle')
}
gradle.taskGraph.whenReady {
    def device = file('tools/art/render_device.py')
    def font = file(System.getenv('SHIYUN_CALLIGRAPHY'))
    ['bakeScene', 'prepareDinnerFrames', 'prepareLunchRoom'].each { name ->
        def inputs = tasks.named(name).get().inputs
        assert inputs.properties.renderDevice == 'CPU' : name
        assert device in inputs.files.files : name
    }
    ['prepareDinnerBowl', 'prepareThreeTakes'].each { name ->
        assert font in tasks.named(name).get().inputs.files.files : name
    }
    println 'BAKE_INPUTS_OK'
}
"""


class BakeInputsTest(unittest.TestCase):
    def test_device_and_custom_font_are_gradle_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'settings.gradle').touch()
            (Path(tmp) / 'build.gradle').write_text(CHECK, encoding='utf-8')
            # dry-run 只检查文件身份，不读取字形。
            font = Path(tmp) / 'font with spaces.ttc'
            font.touch()
            result = subprocess.run(
                [WRAPPER, '--offline', '--dry-run', '--console=plain', '--no-daemon',
                 f'-PsourceDir={ROOT / "app"}', 'prepareDinnerFrames'],
                cwd=tmp, env=dict(os.environ, SHIYUN_RENDER_DEVICE='CPU', SHIYUN_CALLIGRAPHY=str(font)),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn('BAKE_INPUTS_OK', result.stdout)


if __name__ == '__main__':
    unittest.main()
