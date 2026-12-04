"""Launch CloudCompare with its bundled Python, isolated from Conda."""
import argparse, os, subprocess, shutil
from pathlib import Path

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--exe', default=os.environ.get('CLOUDCOMPARE_EXE') or shutil.which('CloudCompare') or r'C:\Program Files\CloudCompare\CloudCompare.exe')
    parser.add_argument('--script', help='Processing script for CLI mode (no GUI rendering)')
    parser.add_argument('--no-viewer', action='store_true', help='Open CloudCompare without the capture settings viewer')
    parser.add_argument('--input-dir', help='Import point clouds recursively, preserving directory groups')
    args = parser.parse_args()
    if args.input_dir and (args.script or args.no_viewer):parser.error('--input-dir requires the capture viewer')
    root = Path(__file__).resolve().parent.parent
    (root/'outputs').mkdir(exist_ok=True)
    from c3capture.config_files import ensure_config
    ensure_config(root/'automation'/'job.json')
    exe = Path(args.exe)
    if not exe.is_file():
        raise FileNotFoundError(exe)
    env = {k:v for k,v in os.environ.items()
           if not k.upper().startswith(('CONDA','_CONDA','PYTHON','QT_'))}
    embedded = exe.parent / 'plugins' / 'Python'
    if embedded.is_dir():
        env['PYTHONHOME'] = str(embedded)
    if not args.script and not args.no_viewer:
        # PythonRuntime ignores PYTHONPATH in its isolated interpreter.
        from PyQt5.QtCore import QSettings
        settings=QSettings('CCCorp','CloudCompare:PythonRuntime.Settings')
        paths=settings.value('PluginPaths',[],type=list)
        plugin_path=str(root/'automation'/'plugins')
        if plugin_path not in paths:
            settings.setValue('PluginPaths',paths+[plugin_path])
            settings.sync()
            if settings.status()!=QSettings.NoError:
                raise RuntimeError('Could not register capture plugin directory')
        env['CC_CAPTURE_VIEWER']='1'
        if args.input_dir:
            from c3capture.directory_input import directory_groups
            from c3capture.friendly_errors import UserError, describe_error
            try:
                directory_groups(args.input_dir)
            except (OSError, UserError) as error:
                parser.error(describe_error(error, '点群の検索') + '\n詳細: ' + str(error))
            env['CC_CAPTURE_INPUT_DIR']=str(Path(args.input_dir).expanduser().resolve())
    command = [str(exe)]
    if args.script:
        command += ['-SILENT','-LOG_FILE',str(root/'outputs'/'last_cli.log'),
                    '-AUTO_SAVE','OFF','-PYTHON_SCRIPT',str(Path(args.script).resolve())]
    return subprocess.run(command, env=env, cwd=str(root)).returncode

if __name__ == '__main__':
    raise SystemExit(main())
