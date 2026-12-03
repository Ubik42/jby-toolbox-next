"""Install or uninstall the Maya 2025 unified toolbox as a Maya module.

Usage (any Python 3, or drag install/install.mel into Maya):
    python install/install.py                # install for the current user
    python install/install.py --uninstall    # remove the module file
    python install/install.py --maya-app-dir D:/maya_prefs

Installing writes one file, <MAYA_APP_DIR>/modules/ubik_maya_tools.mod, pointing at
this package's src directory. Nothing else in Maya's preferences is changed. The
workbench shelf button is optional: run the tool "安装查看或移除工具架快捷入口" inside Maya.
"""
import argparse
import os
import sys
from pathlib import Path

MODULE = 'ubik_maya_tools'
VERSION = '0.2.0'
ROOT = Path(__file__).resolve().parents[1]


def maya_app_dir(explicit=None):
    if explicit:
        return Path(explicit)
    if os.environ.get('MAYA_APP_DIR'):
        return Path(os.environ['MAYA_APP_DIR'])
    home = Path.home()
    documents = home / 'Documents'
    return documents / 'maya' if documents.exists() else home / 'maya'


def module_file(app_dir):
    return app_dir / 'modules' / (MODULE + '.mod')


def install(app_dir):
    if not (ROOT / 'src' / MODULE / '__init__.py').exists():
        raise SystemExit('安装包缺少 src/ubik_maya_tools。')
    target = module_file(app_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        f'+ MAYAVERSION:2025 {MODULE} {VERSION} {ROOT.as_posix()}\n'
        'PYTHONPATH +:= src\n'
        f'+ MAYAVERSION:2026 {MODULE} {VERSION} {ROOT.as_posix()}\n'
        'PYTHONPATH +:= src\n', encoding='utf-8')
    return target


def uninstall(app_dir):
    target = module_file(app_dir)
    if target.exists():
        target.unlink()
        return target
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description='安装或卸载 Maya 统一工具。')
    parser.add_argument('--uninstall', action='store_true')
    parser.add_argument('--maya-app-dir')
    args = parser.parse_args(argv)
    app_dir = maya_app_dir(args.maya_app_dir)
    if args.uninstall:
        removed = uninstall(app_dir)
        print(f'已删除 {removed}' if removed else f'未找到 {module_file(app_dir)}，无需卸载。')
        print('如已安装工具架按钮，请在 Maya 中用“安装查看或移除工具架快捷入口”移除，或直接删除该按钮。')
    else:
        print(f'已写入 {install(app_dir)}')
        print('重启 Maya 2025 后，在脚本编辑器运行：from ubik_maya_tools.ui.window import show; show()')
    return 0


def onMayaDroppedPythonFile(*_):
    """Maya drag-and-drop entry: install, then open the workbench in this session."""
    target = install(maya_app_dir(os.environ.get('MAYA_APP_DIR')))
    src = str(ROOT / 'src')
    if src not in sys.path:
        sys.path.insert(0, src)
    from ubik_maya_tools.ui.window import show
    show()
    print(f'已写入 {target}；之后启动 Maya 会自动加载工具路径。')


if __name__ == '__main__':
    sys.exit(main())
