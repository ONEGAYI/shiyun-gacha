"""离线检查 Android 变体和任务图。仅在临时工程中执行微型整包交接，不制片或生成 APK。"""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew")
PACKAGE = "com.suian.shiyungacha.probe"
THREE = {"prepareThreeTakes", "compileThreeMaterials"}
BOARD = {"shootAnimatic", "mixAnimatic"}
FEAST = {"prepareFeastTable", "prepareFeastControls"}
LEGACY = {"prepareFeastPlates", "prepareFeastInk"}
REPORTS = {"catalog.csv", "plates.json", "bowl.json"}
PACK_SCRIPTS = {"tools/breakfast/tray_quality.py"} | {
    f"tools/pack/{name}.py" for name in
    ("official", "pack_list", "sypack", "tray_model", "collection", "food_cost", "handoff")
}
FONT = ROOT / "build/font with spaces.ttc"
LUNCH = {"prepareLunch" + key for key in ("Canal", "Room", "Sound", "Camera")}

# 读取 AGP 实际配置；仅看 APK 的任务名无法发现挂错 Manifest、资源目录或测试源集。
INSPECT = """
def variants = [:]
gradle.beforeProject { p ->
    p.pluginManager.withPlugin('com.android.application') {
        p.androidComponents.onVariants(p.androidComponents.selector().all()) { v ->
            variants[v.name] = v
        }
    }
}
gradle.taskGraph.whenReady { graph ->
    def app = gradle.rootProject.project(':app')
    def name = graph.hasTask(':app:assembleProbe') || graph.hasTask(':app:prepareBasePack') ? 'probe' : 'animatic'
    def variant = variants[name]
    def build = app.android.buildTypes[name]
    def sources = app.android.sourceSets[name]
    def main = app.android.sourceSets.main
    def tests = app.android.sourceSets['test' + name.capitalize()]
    def kotlin = app.tasks.named("compile${name.capitalize()}Kotlin").get()
    def path = { file -> app.relativePath(file).replace(File.separator, '/') }
    // assemble 的任务排序不能证明 lint 单独运行时能拿到食器；沿依赖边检查。
    def usesSparrow = [] as Set
    def usesBirdSound = [] as Set
    def usesDinner = [] as Set
    def usesFoldAudio = [] as Set
    def usesPlates = [] as Set
    def usesPack = [] as Set
    def usesMarket = [] as Set
    def usesStorefront = [] as Set
    graph.allTasks.each { task ->
        if (task.path == ':app:prepareSparrow' ||
                graph.getDependencies(task).any { it in usesSparrow }) usesSparrow.add(task)
        if (task.path == ':app:prepareSparrowSound' ||
                graph.getDependencies(task).any { it in usesBirdSound }) usesBirdSound.add(task)
        if (task.path == ':app:prepareDinner' ||
                graph.getDependencies(task).any { it in usesDinner }) usesDinner.add(task)
        if (task.path == ':app:prepareFoldAudio' ||
                graph.getDependencies(task).any { it in usesFoldAudio }) usesFoldAudio.add(task)
        if (task.path == ':app:prepareFeastPlates' ||
                graph.getDependencies(task).any { it in usesPlates }) usesPlates.add(task)
        if (task.path == ':app:prepareBasePack' ||
                graph.getDependencies(task).any { it in usesPack }) usesPack.add(task)
        if (task.path == ':app:prepareMarketAssets' ||
                graph.getDependencies(task).any { it in usesMarket }) usesMarket.add(task)
        if (task.path == ':app:prepareStorefront' ||
                graph.getDependencies(task).any { it in usesStorefront }) usesStorefront.add(task)
    }
    def info = [
        id: variant.applicationId.get(), code: variant.outputs.first().versionCode.get(),
        signing: build.signingConfig?.name, debuggable: build.debuggable,
        minify: build.minifyEnabled, shrink: build.shrinkResources,
        version: variant.outputs.first().versionName.get(),
        familyTitle: build.manifestPlaceholders["familyTitle"],
        manifest: path(sources.manifest.srcFile),
        java: sources.java.srcDirs.collect(path), tests: tests.java.srcDirs.collect(path),
        assets: sources.assets.srcDirs.collect(path), res: sources.res.srcDirs.collect(path),
        commonAssets: main.assets.srcDirs.collect(path), commonRes: main.res.srcDirs.collect(path),
        boardActivity: kotlin.sources.files.any { it.name == "AnimaticActivity.kt" },
        homeTrack: variant.buildConfigFields.get()["HOME_TRACK"]?.value,
        storefrontConsumers: usesStorefront*.name,
        legacyAudio: graph.allTasks.findAll { it.name in ['bakeSound', 'mixAnimatic'] }.collectEntries {
            // 归档可以尚未还原。检查声明的文件，而不是磁盘上此刻恰好存在的子集。
            [(it.name): it.inputs.files.files.findAll { it.name.endsWith('.wav') }*.name.sort()]
        },
        tasks: graph.allTasks.findAll { it.project == app }*.name,
        syncPack: graph.allTasks.find {
            it.path == ':app:prepareBasePack' && it instanceof org.gradle.api.tasks.Sync
        }?.with {
            [destination: path(it.destinationDir), sources: it.source.files.collect(path)]
        },
        imports: graph.allTasks.findAll { it.name in ['buildBasePack', 'prepareMarketAssets', 'prepareFeastControls',
            'prepareFeastPlates', 'prepareFeastInk', 'prepareDinnerBowl'] }.collectEntries {
            [(it.name): [inputs: it.inputs.files.files*.absolutePath,
                         outputs: it.outputs.files.files.collect(path),
                         args: it instanceof org.gradle.api.tasks.Exec ? it.args : []]]
        },
        plateConsumers: usesPlates*.name, packConsumers: usesPack*.name, sparrowConsumers: usesSparrow*.name,
        marketConsumers: usesMarket*.name,
        birdSoundConsumers: usesBirdSound*.name, dinnerConsumers: usesDinner*.name, foldAudioConsumers: usesFoldAudio*.name,
    ]
    println 'FAMILY=' + groovy.json.JsonOutput.toJson(info)
}
"""


def inspect(variant, *flags, release=None, manual=(), root=ROOT):
    env = dict(os.environ, SHIYUN_CALLIGRAPHY=str(FONT))
    if release is None:
        env.pop("SHIYUN_OFFICIAL", None)
    else:
        env["SHIYUN_OFFICIAL"] = str(release)
    with TemporaryDirectory() as temp:
        init = Path(temp) / "inspect.gradle"
        init.write_text(INSPECT, encoding="utf-8")
        requests = manual or [f":app:test{variant}UnitTest", f":app:assemble{variant}",
                              *([":app:lintProbe"] if variant == "Probe" else [])]
        result = subprocess.run([
            WRAPPER, "--offline", "--dry-run", "--console=plain", "-I", init, *flags, *requests,
        ], cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace")
        for line in result.stdout.splitlines():
            if not result.returncode and line.startswith("FAMILY="):
                return json.loads(line.removeprefix("FAMILY="))
        raise AssertionError(f"Gradle exit={result.returncode}\n{result.stdout}")


class FamilyBuild(unittest.TestCase):
    def assert_projection(self, model, *, family, triple):
        assets = set(model["commonAssets"] + model["assets"])
        res = set(model["commonRes"] + model["res"])
        self.assertEqual(not family, model["boardActivity"])
        self.assertEqual("0" if family else "R.raw.plunge", model["homeTrack"])
        self.assertEqual(family, "build/generated/storefront/assets" in assets)
        self.assertEqual(family, "build/generated/storefront/res" in res)
        self.assertEqual(family, "build/generated/market/assets" in assets)
        self.assertNotIn("build/generated/base-pack/assets", assets)
        self.assertFalse({"buildBasePack", "prepareBasePack"}.intersection(model["tasks"]))
        self.assertFalse(model["packConsumers"])
        self.assertEqual(family, bool(model["marketConsumers"]))
        for path in ("build/generated/shiyun/assets", "build/stage-materials",
                     "build/generated/animatic/assets"):
            self.assertEqual(not family, path in assets, path)
        for path in ("build/generated/shiyun/res", "build/generated/animatic/res"):
            self.assertEqual(not family, path in res, path)
        for path in ("build/generated/three/assets", "build/three-materials"):
            self.assertEqual(triple, path in assets, path)
        self.assertEqual(THREE if triple else set(), THREE.intersection(model["tasks"]))
        self.assertEqual(set() if family else BOARD, BOARD.intersection(model["tasks"]))
        # 家庭版的组装、单测和 lint 均不能触发旧混音；原版审片仍要提供完整舞台。
        tasks = model["tasks"]
        self.assertEqual(not family, "bakeSound" in tasks)
        self.assertEqual(not family, "generateStage" in tasks)
        masters = ["air.wav", "foley.wav", "score.wav"]
        self.assertEqual({} if family else {"bakeSound": masters, "mixAnimatic": masters},
                         model["legacyAudio"])
        self.assertTrue({"bakeScene", "bakeMotion", "bakeClouds", "bakeIllustrations", "bakePorcelain"}
                        .issubset(tasks))
        if family:
            self.assertIn("lintAnalyzeProbe", tasks)
            self.assertIn("testProbeUnitTest", tasks)
        self.assertIn("compileStage", model["tasks"])
        for scene in ("sparrow", "dinner"):
            self.assertNotIn(f"build/generated/{scene}/assets", assets)
            self.assertEqual(family, f"build/generated/{scene}-live/assets" in assets)
        self.assertNotIn("prepareDinnerFrames", model["tasks"])
        if family:
            for task in ("mergeProbeAssets", "mergeProbeResources",
                         "generateProbeLintVitalReportModel", "lintVitalAnalyzeProbe"):
                self.assertIn(task, model["storefrontConsumers"])
        else:
            self.assertFalse(model["storefrontConsumers"])

    def assert_feast(self, model, variant, *, release=None):
        self.assertIn("src/feast/java", model["java"])
        self.assertIn("src/feastTest/java", model["tests"])
        self.assert_projection(model, family=variant == "Probe", triple=variant == "Animatic")
        self.assertIn("build/generated/feast-table/assets", model["assets"])
        for folder in ("feast-trays", "feast-signs"):
            self.assertEqual(variant == "Animatic", f"build/generated/{folder}/assets" in model["assets"])
        tasks = model["tasks"]
        self.assertFalse(FEAST.difference(tasks))
        if variant == "Probe":
            self.assertTrue((LEGACY | {"prepareDinnerBowl", "prepareFeastCatalog"}).isdisjoint(tasks))
            self.assertFalse(model["plateConsumers"])
            self.assert_market_import(model, release or ROOT / "official")
            return
        self.assertTrue(LEGACY.issubset(tasks))
        self.assertIn("mergeAnimaticAssets", model["plateConsumers"])
        self.assertLess(tasks.index("prepareFeastControls"), tasks.index("prepareFeastInk"))
        self.assertLess(tasks.index("prepareFeastInk"), tasks.index("mergeAnimaticAssets"))

    def test_manual_legacy_assets_use_locked_models_without_building_the_app(self):
        release = ROOT / "build/official release"
        model = inspect("Animatic", release=release, manual=(
            ":app:prepareFeastCatalog", ":app:prepareFeastInk", ":app:prepareDinnerBowl"))
        self.assertEqual(LEGACY | {"prepareFeastControls", "prepareFeastCatalog", "prepareDinnerBowl"},
                         set(model["tasks"]))
        self.assertIn("prepareFeastCatalog", model["plateConsumers"])
        lock = ROOT / "art/official.lock.json"
        keys = {row["model"] for row in json.loads(lock.read_bytes())["catalog"]["foods"]}
        keys.remove("braise")
        self.assertEqual(135, len(keys))
        buttons = {"home", "wall", "menu", "open", "accept", "again", "mix", "book", "mark", "finish"}
        controls = {ROOT / f"app/build/generated/feast-controls/assets/feast/ink/{key}.png" for key in buttons}
        for task, folder, names in [
            ("prepareFeastPlates", "feast-trays", {f"mesh/{k}.tray" for k in keys}),
            ("prepareFeastInk", "feast-signs", {f"ink/{k}.png" for k in keys}),
            ("prepareDinnerBowl", "dinner-bowl", {"mesh/braise.tray", "ink/braise.png", "catalog/braise.png"}),
        ]:
            with self.subTest(task=task):
                spec = model["imports"][task]
                expected = {release / f"legacy/{folder}/assets/feast/{name}" for name in names}
                if task == "prepareFeastInk":
                    expected.update(controls)
                self.assertEqual({lock} | expected, set(map(Path, spec["inputs"])))
                self.assertEqual([f"build/generated/{folder}/assets"], spec["outputs"])

    def assert_market_import(self, model, release):
        controls = model["imports"]["prepareFeastControls"]
        self.assertEqual({ROOT / "tools/breakfast/feast_type.py", ROOT / "tools/pack/lettering.py", FONT},
                         set(map(Path, controls["inputs"])))
        self.assertEqual(["-B", "tools/breakfast/feast_type.py"], controls["args"][:2])
        self.assertEqual("--buttons-only", controls["args"][-1])
        importer = model["imports"]["prepareMarketAssets"]
        source = release / "market"
        lock = ROOT / "art/market.lock.json"
        files = set(json.loads(lock.read_bytes())["files"])
        self.assertEqual(153, len(files))
        self.assertEqual({"shiyun-index.json"}, {p for p in files if p.endswith(".json")})
        self.assertEqual(136, len([p for p in files if p.endswith(".webp")]))
        self.assertEqual(16, len([p for p in files if p.endswith(".sypack")]))
        self.assertEqual(["-B", "tools/pack/market_assets.py", "prepare", str(source),
                          str(ROOT / "app/build/tmp/prepareMarketAssets/assets")], importer["args"])
        self.assertEqual({lock} | {source / name for name in files} |
                         {ROOT / f"tools/pack/{name}.py" for name in
                          ("market_assets", "market_publish", "handoff", "sypack", "tray_model")},
                         set(map(Path, importer["inputs"])))
        self.assertEqual(["build/generated/market/assets"], importer["outputs"])
        self.assertNotIn("testProbeUnitTest", model["marketConsumers"])
        for name in ("mergeProbeAssets", "generateProbeLintVitalReportModel", "lintVitalAnalyzeProbe",
                     "generateProbeLintReportModel", "lintAnalyzeProbe"):
            self.assertIn(name, model["marketConsumers"])
        self.assertLess(model["tasks"].index("prepareMarketAssets"), model["tasks"].index("mergeProbeAssets"))

    def assert_pack_handoff(self, root, keys):
        release = root / "build/official release"
        model = inspect("Probe", release=release, manual=(":app:prepareBasePack",), root=root)
        self.assertEqual(PACKAGE, model["id"])
        self.assertEqual(["buildBasePack", "prepareBasePack"], model["tasks"])
        self.assertFalse(model["marketConsumers"])
        importer = model["imports"]["buildBasePack"]
        self.assertEqual(["-B", "tools/pack/official.py", "prepare", str(release), str(root / "app/build")],
                         importer["args"])
        packs = [f"{key}.sypack" for key in keys]
        inputs = list(map(Path, importer["inputs"]))
        self.assertEqual(packs, [p.name for p in inputs if p.suffix == ".sypack"])
        self.assertEqual({root / "art/official.lock.json"} | {root / name for name in PACK_SCRIPTS} |
                         {release / name for name in set(packs) | REPORTS | {"catalog.json"}}, set(inputs))
        staged = {f"build/packs/{name}" for name in packs}
        self.assertEqual(staged | {f"build/reports/base-pack/{name}" for name in REPORTS} |
                         {"build/intermediates/official-packs.json"}, set(importer["outputs"]))
        self.assertEqual("build/generated/base-pack/assets", model["syncPack"]["destination"])
        self.assertEqual({path for path in staged if (root / "app" / path).is_file()},
                         set(model["syncPack"]["sources"]))
        self.assertNotIn(model["syncPack"]["destination"], model["assets"])
        self.assertFalse(any(path.startswith(folder + "/") for path in staged for folder in model["assets"]))

    def test_manual_base_pack_keeps_legacy_handoff_without_market_or_apk(self):
        lock = json.loads((ROOT / "art/official.lock.json").read_bytes())
        self.assert_pack_handoff(ROOT, lock["catalog"]["packs"])

    def test_manual_pack_graph_tracks_declared_order_and_removals(self):
        # 用临时工程改变交接清单，不碰并行构建正在用的锁、缓存和成品。
        self.enterContext(patch.object(sys, "path", [str(ROOT / "tools/pack"), *sys.path]))
        from test_official import make_release, official

        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        for name in ("settings.gradle", "build.gradle", "gradle.properties", "app/version.properties",
                     "art/market.lock.json", "art/market/stalls.json", *PACK_SCRIPTS,
                     *(p.relative_to(ROOT) for p in (ROOT / "app").glob("*.gradle"))):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, root / name)
        lock = root / "art/official.lock.json"
        release = root / "build/official release"
        cache = root / "app/build/packs"
        assets = root / "app/build/generated/base-pack/assets/packs"
        cache.mkdir(parents=True)
        (cache / "local.sypack").touch()

        def prepare(*, success=True):
            result = subprocess.run(
                [WRAPPER, "--offline", "--console=plain", ":app:prepareBasePack"], cwd=root,
                env=dict(os.environ, SHIYUN_OFFICIAL=str(release), SHIYUN_PYTHON=sys.executable),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
            self.assertEqual(success, result.returncode == 0, result.stdout)
            return result.stdout

        def handoff(keys):
            with redirect_stdout(StringIO()):
                make_release(release, keys)
                official.pin(release, lock)
            data = json.loads(lock.read_bytes())
            data["packs"] = dict(reversed(data["packs"].items()))
            lock.write_text(json.dumps(data), encoding="utf-8")
            prepare()
            names = {f"{key}.sypack" for key in keys}
            self.assertEqual(names | {"local.sypack"}, {p.name for p in cache.iterdir()})
            self.assertEqual(names, {p.name for p in assets.iterdir()})
            for name in names:
                self.assertEqual((release / name).read_bytes(), (assets / name).read_bytes())

        handoff(["base"])
        expanded = ["z-test", "base", "tea"]
        handoff(expanded)
        self.assert_pack_handoff(root, expanded)
        # 只动新包不动锁，必须触发校验，且失败时不覆盖上次成功交接的成品。
        original = (release / "z-test.sypack").read_bytes()
        (release / "z-test.sypack").write_bytes(b"broken")
        self.assertIn("z-test.sypack", prepare(success=False))
        for folder in (cache, assets):
            self.assertEqual(original, (folder / "z-test.sypack").read_bytes())
        handoff(["tea", "base"])
        (assets / "stale.sypack").touch()
        self.assertIn(":app:buildBasePack UP-TO-DATE", prepare())
        self.assertFalse((assets / "stale.sypack").exists())

        lock.write_text(json.dumps({"format": 1, "catalog": {"packs": ["../bad"]}, "packs": {"../bad": {}}}))
        with self.assertRaisesRegex(AssertionError, "official.lock.json"):
            inspect("Probe", manual=(":app:prepareBasePack",), root=root)
        model = inspect("Probe", manual=(":app:prepareMarketAssets",), root=root)
        self.assertEqual(["prepareMarketAssets"], model["tasks"])

    def test_daily_compilation_has_no_production_assets_or_packaging(self):
        flags = [WRAPPER, "--offline", "--dry-run", "--console=plain",
                 "-PshiyunDistribution=true", "-PshiyunCodeOnly"]

        def plan(*tasks):
            return subprocess.run([*flags, *tasks], cwd=ROOT, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")

        result = plan(":app:testProbeUnitTest")
        self.assertEqual(0, result.returncode, result.stdout)
        tasks = {line.split()[0].removeprefix(":app:") for line in result.stdout.splitlines()
                 if line.startswith(":app:")}
        self.assertTrue({"compileProbeKotlin", "compileProbeUnitTestKotlin", "testProbeUnitTest"} <= tasks)
        self.assertFalse({t for t in tasks if t.startswith(("bake", "prepareFeast", "prepareLunch",
                          "prepareDinner", "prepareSparrow", "prepareFold")) or t in
                          ("compileStage", "prepareStorefront", "generateStage", "buildBasePack",
                           "prepareBasePack", "prepareMarketAssets", "packageProbe", "assembleProbe")})
        refused = plan(":app:testProbeUnitTest", ":app:assembleProbe")
        self.assertNotEqual(0, refused.returncode, refused.stdout)
        self.assertIn("shiyunCodeOnly", refused.stdout)

    def test_default_probe(self):
        model = inspect("Probe")
        self.assertEqual(PACKAGE, model["id"])
        self.assertEqual("食运降临", model["familyTitle"])
        self.assertEqual("debug", model["signing"])
        self.assertFalse(model["minify"] or model["shrink"])
        self.assertFalse(model["debuggable"])
        self.assertGreaterEqual(model["code"], 10)
        self.assertEqual("src/probe/AndroidManifest.xml", model["manifest"])
        self.assertIn("src/animatic/java", model["java"])
        self.assertNotIn("compileAnimaticKotlin", model["tasks"])
        self.assert_feast(model, "Probe")
        self.assertIn("build/generated/market/assets", model["assets"])
        self.assertIn("prepareSparrow", model["tasks"])
        self.assertNotIn("build/generated/dinner-bowl/assets", model["assets"])
        self.assertNotIn("build/generated/feast-catalog/assets", model["assets"])
        self.assertIn("build/generated/feast-controls/assets", model["assets"])
        for stem, consumers in (("sparrow-live", "birdSoundConsumers"), ("dinner-live", "dinnerConsumers"),
                                ("fold-audio", "foldAudioConsumers")):
            self.assertIn(f"build/generated/{stem}/assets", model["assets"])
            self.assertNotIn("testProbeUnitTest", model[consumers])
            for name in ("mergeProbeAssets", "generateProbeLintVitalReportModel", "lintVitalAnalyzeProbe"):
                self.assertIn(name, model[consumers])
        self.assertNotIn("testProbeUnitTest", model["sparrowConsumers"])
        for name in ("mergeProbeAssets", "generateProbeLintVitalReportModel", "lintVitalAnalyzeProbe"):
            self.assertIn(name, model["sparrowConsumers"])
        for part in ("canal", "room", "sound", "camera"):
            self.assertIn(f"build/generated/lunch-{part}/assets", model["assets"])
        self.assertTrue((LUNCH | {"prepareFeastControls", "prepareMarketAssets"}).issubset(model["tasks"]))
        self.assertNotIn("prepareFeastCatalog", model["tasks"])
        for name in LUNCH:
            self.assertLess(model["tasks"].index(name), model["tasks"].index("mergeProbeAssets"))

    def test_distribution_preserves_family_but_is_unsigned_and_separate(self):
        release = ROOT / "build/official release"
        model = inspect("Probe", "-PshiyunDistribution=true", release=release)
        self.assertEqual("com.suian.shiyungacha", model["id"])
        self.assertIsNone(model["signing"])
        self.assertTrue(model["minify"] and model["shrink"])
        self.assertIn("minifyProbeWithR8", model["tasks"])
        self.assertEqual("食运降临·正式", model["familyTitle"])
        self.assertFalse(model["debuggable"])
        self.assertEqual("src/probe/AndroidManifest.xml", model["manifest"])
        versions = dict(line.split("=", 1) for line in
                        (ROOT / "app/version.properties").read_text().splitlines() if "=" in line)
        self.assertEqual(versions["versionName"], model["version"])
        self.assertEqual(int(versions["versionCode"]), model["code"])
        self.assertIn("build/generated/market/assets", model["assets"])
        self.assertTrue({"prepareLunchRoom", "prepareSparrow", "prepareDinner", "prepareMarketAssets"}
                        .issubset(model["tasks"]))
        self.assert_feast(model, "Probe", release=release)

    def test_standalone_feast(self):
        model = inspect("Animatic", "-Ptriptych", "-Pfeast")
        self.assertEqual(PACKAGE + ".animatic.feast", model["id"])
        self.assertEqual("src/feast/AndroidManifest.xml", model["manifest"])
        self.assertNotIn("compileProbeKotlin", model["tasks"])
        self.assert_feast(model, "Animatic")
        self.assertNotIn("build/generated/base-pack/assets", model["assets"])
        self.assertFalse(model["packConsumers"])
        self.assertNotIn("prepareSparrow", model["tasks"])
        self.assertNotIn("prepareDinnerBowl", model["tasks"])
        self.assertFalse(model["dinnerConsumers"] or model["birdSoundConsumers"])
        self.assertFalse(model["foldAudioConsumers"])
        self.assertNotIn("prepareFeastCatalog", model["tasks"])
        self.assertFalse(any("lunch-" in folder for folder in model["assets"]))
        self.assertTrue((LUNCH - {"prepareLunchCamera"}).isdisjoint(model["tasks"]))

    def test_screenings_do_not_package_feast(self):
        for flags, suffix in [((), ".animatic"), (("-Ptriptych",), ".animatic.trio")]:
            with self.subTest(suffix=suffix):
                model = inspect("Animatic", *flags)
                self.assertEqual(PACKAGE + suffix, model["id"])
                self.assertEqual("src/animatic/AndroidManifest.xml", model["manifest"])
                self.assertNotIn("src/feast/java", model["java"])
                self.assertNotIn("src/feastTest/java", model["tests"])
                self.assertFalse(any("feast-" in path for path in model["assets"]))
                self.assertFalse(model["packConsumers"])
                self.assertFalse(model["dinnerConsumers"] or model["birdSoundConsumers"])
                self.assertFalse(model["foldAudioConsumers"])
                self.assertTrue((FEAST | LEGACY | LUNCH).isdisjoint(model["tasks"]))
                self.assert_projection(model, family=False, triple=bool(flags))


if __name__ == "__main__":
    unittest.main()
