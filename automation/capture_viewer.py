"""Interactive settings and rendered preview inside CloudCompare's Python runtime."""
import copy
import importlib
import json
from c3capture.friendly_errors import UserError, describe_error, show_error
import math
import tempfile
import time
from pathlib import Path

from PyQt5.QtCore import Qt, QTimer, QUrl
from PyQt5.QtGui import QImage, QPixmap, QDesktopServices, QIcon
from PyQt5.QtWidgets import (QDialog,QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,
    QLabel,QPushButton,QLineEdit,QSpinBox,QDoubleSpinBox,QCheckBox,QComboBox,
    QTableWidget,QTableWidgetItem,QTreeWidget,QTreeWidgetItem,QHeaderView,QFileDialog,QMessageBox,QSplitter)

from c3capture import camera_plan
from c3capture import scene_groups
from c3capture.config_files import ensure_config


def load_capture_job():
    import capture_job
    return importlib.reload(capture_job)


class Preview:
    def __init__(self,settings,member,groups=None):
        import pycc,cccorelib
        self.cc=pycc.GetGUIInstance()
        self.w=self.cc.getActiveGLWindow()
        self.root=self.cc.dbRootObject()
        self.states=scene_groups.snapshot(self.root)
        self.selection=scene_groups.selection_snapshot(self.root)
        self.saved=pycc.cc2DViewportObject('Before preview')
        self.saved.setParameters(self.w.getViewportParameters())
        self.pivot=self.w.getPivotVisibility()
        self.clipping=self.w.clippingPlanesEnabled()
        self.tmp=tempfile.TemporaryDirectory(prefix='cc-preview-')
        self.png=Path(self.tmp.name)/'frame.png'
        self.settings=settings
        try:
            capture_job=load_capture_job()
            loaded=[]
            for item in settings['inputs']:
                obj=capture_job._load_member(self.cc,item,settings['name'])
                loaded.append(obj)
            bounds=capture_job.framing_bounds(self.cc,groups or [settings],settings,settings['inputs'][member],self.w)
            bbox=pycc.ccBBox(cccorelib.CCVector3(*bounds[0]),cccorelib.CCVector3(*bounds[1]),True)
            factor=min(640/settings['width'],360/settings['height'],1)
            self.width=max(2,2*round(settings['width']*factor/2))
            self.height=max(2,2*round(settings['height']*factor/2))
            fit=camera_plan.fit_sphere(bounds,self.width,self.height,settings['margin'])
            self.w.setPerspectiveState(False,True)
            self.w.setClippingPlanesEnabled(False)
            self.w.setPivotVisibility(pycc.ccGLWindowInterface.PIVOT_HIDE)
            self.w.updateConstellationCenterAndZoom(bbox)
            self.w.setPointSize(max(1,settings['point_size']*factor))
            self.base=pycc.cc2DViewportObject('Preview camera')
            self.base.setParameters(self.w.getViewportParameters())
            size=self.w.getScreenSize()
            if min(size.width(),size.height())<=0:
                raise ValueError('CloudCompareの3D画面を表示してください')
            self.zoom=max(self.width/size.width(),self.height/size.height())*1.002
            capture_job._enable_only(self.root,[loaded[member]])
            if not self.w.renderToFile(str(self.png),self.zoom,True,False):
                raise UserError('プレビューを描画できません。3D画面を表示し、解像度を下げて再試行してください。')
            self.rendered=QImage(str(self.png)).size()
            self.world_width=fit['world_per_pixel']*self.rendered.width()
        except BaseException:
            self.close()
            raise

    def image(self,index):
        import cccorelib,capture_job
        frame=self.settings['path']['frames'][index]
        self.w.setViewportParameters(self.base.getParameters())
        self.w.setCustomView(cccorelib.CCVector3d(*frame['forward']),cccorelib.CCVector3d(*frame['up']),False)
        self.w.setCameraFocalToFitWidth(self.world_width)
        self.cc.redrawAll()
        if not self.w.renderToFile(str(self.png),self.zoom,True,False):
            raise UserError('プレビューを描画できません。3D画面を表示し、解像度を下げて再試行してください。')
        image=QImage(str(self.png))
        if image.size()!=self.rendered:
            raise UserError('プレビュー中に3D画面の大きさが変わりました。画面サイズを固定して再開してください。')
        from c3capture.preview_axes import draw_axes
        cropped=QImage.fromData(capture_job._png_bytes(image,self.width,self.height),'PNG')
        return draw_axes(cropped,frame)

    def close(self):
        original={obj.getUniqueID() for obj,_,_ in self.states}
        for i in range(self.root.getChildrenNumber()):
            obj=self.root.getChild(i)
            if obj.getUniqueID() not in original and obj.hasMetaData('codex.capture.source'):
                obj.setEnabled(True)
        scene_groups.restore(self.states)
        scene_groups.restore_selection(self.selection)
        self.w.setViewportParameters(self.saved.getParameters())
        self.w.setPivotVisibility(self.pivot)
        self.w.setClippingPlanesEnabled(self.clipping)
        self.cc.redrawAll()
        self.tmp.cleanup()


def number(value,minimum,maximum,decimals=0):
    widget=QDoubleSpinBox() if decimals else QSpinBox()
    widget.setRange(minimum,maximum)
    if decimals:
        widget.setDecimals(decimals)
    widget.setValue(value)
    return widget


class CaptureViewer(QDialog):
    def __init__(self,path):
        super().__init__()
        self.path=Path(path).resolve()
        self.config={}
        self.preview=None
        self.busy=False
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.setWindowTitle('C³ — 回転と動画の設定')
        icon_path = Path(__file__).resolve().parent.parent / 'assets' / 'branding' / 'c3-icon.png'
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.resize(1160,820)
        layout=QVBoxLayout(self)
        top=QHBoxLayout()
        self.file_label=QLabel(str(self.path))
        top.addWidget(self.file_label,1)
        self.button(top,'設定を開く',self.open_config)
        self.button(top,'設定を保存',self.save_config)
        self.button(top,'別名で保存',self.save_as)
        layout.addLayout(top)
        splitter=QSplitter(Qt.Horizontal)
        layout.addWidget(splitter,1)
        self.editor=QWidget()
        left=QVBoxLayout(self.editor)
        splitter.addWidget(self.editor)
        left.addWidget(QLabel('撮影対象（グループで一括選択、各点群を個別の動画に保存）'))
        self.inputs=QTableWidget(0,3)
        self.inputs.setHorizontalHeaderLabels(['グループ','点群名','点群ファイル'])
        self.inputs.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
        self.inputs.setColumnWidth(0,210)
        self.inputs.setColumnWidth(1,100)
        self.inputs.setMaximumHeight(180)
        self.inputs.hide()
        self.tree=QTreeWidget()
        self.tree.setHeaderLabels(['撮影する点群','参照先'])
        self.tree.setMaximumHeight(260)
        self.tree.itemChanged.connect(self.tree_changed)
        left.addWidget(self.tree)
        self.selection_count=QLabel()
        left.addWidget(self.selection_count)
        actions=QHBoxLayout()
        self.button(actions,'DB Tree全体を取り込む',lambda:self.import_scene(False))
        self.button(actions,'選択中のグループを取り込む',lambda:self.import_scene(True))
        self.button(actions,'全選択',lambda:self.select_all(True))
        self.button(actions,'全解除',lambda:self.select_all(False))
        self.button(actions,'点群を追加',self.add_files)
        self.button(actions,'選択行を除く',self.remove_selected_clouds)
        left.addLayout(actions)
        left.addWidget(QLabel('回転区間 — 全グループ共通。軸は x / y / z または 1,1,1'))
        self.rotations=QTableWidget(0,4)
        self.rotations.setHorizontalHeaderLabels(['回転軸','角度（度・負で逆回転）','秒数','加減速（なめらか / 一定）'])
        self.rotations.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.rotations.setMaximumHeight(180)
        left.addWidget(self.rotations)
        actions=QHBoxLayout()
        self.button(actions,'区間を追加',lambda:self.add_rotation(['z',360,10,'なめらか']))
        self.button(actions,'選択区間を除く',lambda:self.remove_rows(self.rotations))
        self.button(actions,'↑',lambda:self.move_rotation(-1))
        self.button(actions,'↓',lambda:self.move_rotation(1))
        left.addLayout(actions)
        form=QFormLayout()
        left.addLayout(form)
        dims=QHBoxLayout()
        self.width=number(1280,2,16384); self.width.setSingleStep(2)
        self.height=number(720,2,16384); self.height.setSingleStep(2)
        self.fps=number(30,1,120,2)
        for text,widget in [('幅',self.width),('高さ',self.height),('fps',self.fps)]:
            dims.addWidget(QLabel(text));dims.addWidget(widget)
        form.addRow('撮影解像度',dims)
        self.advanced_toggle=QCheckBox('詳細設定（画角・表示・ループ）')
        form.addRow(self.advanced_toggle)
        self.advanced=QWidget()
        advanced_form=QFormLayout(self.advanced)
        advanced_form.setContentsMargins(0,0,0,0)
        self.advanced.hide()
        self.advanced_toggle.toggled.connect(self.advanced.setVisible)
        form.addRow(self.advanced)
        initial=QHBoxLayout()
        self.yaw=number(0,-360,360,2);self.pitch=number(25,-90,90,2)
        self.point=number(2,0.1,20,1);self.margin=number(1.12,1.01,3,2)
        for text,widget in [('初期yaw',self.yaw),('pitch',self.pitch),('点サイズ',self.point),('余白倍率',self.margin)]:
            initial.addWidget(QLabel(text));initial.addWidget(widget)
        advanced_form.addRow('画角・表示',initial)
        scope_row=QHBoxLayout()
        self.framing_scope=QComboBox()
        for label,value in [('小グループ内で共通','group'),('各点群','cloud'),('祖先グループ内で共通','ancestor'),('選択した全点群で共通','all')]:self.framing_scope.addItem(label,value)
        self.framing_depth=number(1,1,100)
        scope_row.addWidget(self.framing_scope);scope_row.addWidget(QLabel('祖先の階層（先頭=1）'));scope_row.addWidget(self.framing_depth)
        advanced_form.addRow('画角の共有範囲',scope_row)
        closing=QHBoxLayout()
        self.loop=QCheckBox('先頭と末尾を一致させる');self.loop.setChecked(True)
        self.close_seconds=number(2,0.1,600,2)
        closing.addWidget(self.loop);closing.addWidget(QLabel('戻り区間（秒）'));closing.addWidget(self.close_seconds)
        advanced_form.addRow('ループ',closing)
        output=QHBoxLayout();self.output=QLineEdit()
        output.addWidget(self.output,1);self.button(output,'選択',self.choose_output)
        form.addRow('保存先',output)
        self.save_stills=QCheckBox('回転区間の境界で静止画も保存')
        self.keep_diagnostics=QCheckBox('診断用JSON・ログも保存')
        form.addRow(self.save_stills);advanced_form.addRow(self.keep_diagnostics)
        self.duration=QLabel()
        left.addWidget(self.duration)
        right=QWidget();right_layout=QVBoxLayout(right);splitter.addWidget(right)
        self.group=QComboBox();self.member=QComboBox()
        right_layout.addWidget(QLabel('プレビュー対象'));right_layout.addWidget(self.group);right_layout.addWidget(self.member)
        self.picture=QLabel('「プレビュー」で回転の向きと速さを確認できます')
        self.picture.setAlignment(Qt.AlignCenter);self.picture.setMinimumSize(400,280)
        self.picture.setStyleSheet('background:#10212f;color:#dae3ee')
        right_layout.addWidget(self.picture,1)
        right_layout.addWidget(QLabel('プレビューは軽量表示です。動画は指定解像度で撮影します。'))
        buttons=QHBoxLayout()
        self.play=self.button(buttons,'プレビュー',self.start_preview)
        self.stop=self.button(buttons,'停止',self.stop_preview)
        self.render=self.button(buttons,'設定を保存して動画を撮影',self.render_video)
        self.open_output=self.button(buttons,'出力フォルダを開く',self.open_last_output)
        self.last_output=None
        self.open_output.setEnabled(False)
        marker=Path(__file__).parent/'last_capture_result.json'
        if marker.is_file():
            try:self.set_last_output(json.loads(marker.read_text(encoding='utf-8-sig')))
            except (OSError,ValueError,KeyError):pass
        layout.addLayout(buttons)
        self.status=QLabel('回転・秒数を編集してプレビューしてください')
        self.status.setWordWrap(True);layout.addWidget(self.status)
        self.inputs.itemChanged.connect(self.refresh_groups)
        self.rotations.itemChanged.connect(self.update_duration)
        self.group.currentIndexChanged.connect(self.refresh_members)
        self.member.currentIndexChanged.connect(self.stop_preview)
        for widget in [self.fps,self.close_seconds]:
            widget.valueChanged.connect(self.update_duration)
        self.loop.toggled.connect(self.update_duration)
        self.load_config(self.path)

    def button(self,layout,text,callback):
        button=QPushButton(text);button.clicked.connect(callback);layout.addWidget(button);return button

    def rows(self,table):
        return [[table.item(r,c).text().strip() if table.item(r,c) else ''
                 for c in range(table.columnCount())] for r in range(table.rowCount())]

    def append_row(self,table,values):
        row=table.rowCount();table.insertRow(row)
        for column,value in enumerate(values):
            table.setItem(row,column,QTableWidgetItem(str(value)))

    def add_rotation(self,values):
        self.append_row(self.rotations,values)

    def remove_rows(self,table):
        for row in sorted({i.row() for i in table.selectedIndexes()},reverse=True):
            table.removeRow(row)
        self.refresh_groups();self.update_duration()

    def move_rotation(self,delta):
        row=self.rotations.currentRow();other=row+delta
        if row<0 or not 0<=other<self.rotations.rowCount():return
        self.rotations.blockSignals(True)
        for c in range(4):
            a=self.rotations.takeItem(row,c);b=self.rotations.takeItem(other,c)
            self.rotations.setItem(row,c,b);self.rotations.setItem(other,c,a)
        self.rotations.blockSignals(False);self.rotations.selectRow(other);self.update_duration()

    def current_config(self):
        cfg=copy.deepcopy(self.config)
        grouped={}
        for row,(name,label,path) in enumerate(self.rows(self.inputs)):
            if not (name and label and path):raise ValueError('点群のグループ・名前・ファイルを入力してください')
            if self.inputs.item(row,0).checkState()==Qt.Unchecked:continue
            source=self.inputs.item(row,2).data(Qt.UserRole)
            if source and 'scene_path' in source:
                if path!=self.scene_text(source):raise ValueError('DB Tree参照は編集せず、取り込みボタンで更新してください')
                item=dict(source,label=label)
            else:item={'label':label,'path':path}
            grouped.setdefault(name,[]).append(item)
        rotations=[]
        for axis,degrees,seconds,easing in self.rows(self.rotations):
            if axis.lower() not in ('x','y','z'):
                axis=[float(v.strip()) for v in axis.split(',')]
            rotations.append({'axis':axis,'degrees':float(degrees),'seconds':float(seconds),'easing':{'なめらか':'smooth','一定':'linear'}.get(easing,easing),'space':'world'})
        cfg.update(groups=[dict({key:value for key,value in next((g for g in cfg['groups'] if g['name']==k),{}).items() if key=='scene_group_path'},name=k,inputs=v) for k,v in grouped.items()],rotations=rotations,
                   width=self.width.value(),height=self.height.value(),fps=self.fps.value(),
                   initial_view={'yaw':self.yaw.value(),'pitch':self.pitch.value()},point_size=self.point.value(),
                   framing_scope=self.framing_scope.currentData(),framing_depth=self.framing_depth.value(),margin=self.margin.value(),loop=self.loop.isChecked(),loop_close_seconds=self.close_seconds.value(),
                   save_stills=self.save_stills.isChecked(),keep_diagnostics=self.keep_diagnostics.isChecked(),output_dir=self.output.text().strip())
        if not cfg['output_dir']:raise UserError('保存先を指定してください。')
        camera_plan.validate_config(cfg,self.path)
        return cfg

    def load_config(self,path):
        self.stop_preview()
        cfg=json.loads(Path(path).read_text(encoding='utf-8-sig'))
        # A single global camera path is intentionally used for all groups in this editor.
        self.path=Path(path).resolve();self.config=cfg
        self.file_label.setText(str(self.path))
        self.inputs.blockSignals(True);self.inputs.setRowCount(0)
        for group in cfg['groups']:
            for item in group['inputs']:
                self.add_input_row(group['name'],item,group.get('enabled',True),group.get('warnings',[]))
        self.inputs.blockSignals(False)
        self.rotations.blockSignals(True);self.rotations.setRowCount(0)
        for segment in cfg['rotations']:
            axis=segment['axis']
            if not isinstance(axis,str):axis=','.join(map(str,axis))
            self.add_rotation([axis,segment['degrees'],segment['seconds'],{'smooth':'なめらか','linear':'一定'}.get(segment.get('easing','smooth'),segment.get('easing'))])
        self.rotations.blockSignals(False)
        for widget,key in [(self.width,'width'),(self.height,'height'),(self.fps,'fps'),
                           (self.point,'point_size'),(self.margin,'margin'),(self.close_seconds,'loop_close_seconds')]:
            widget.setValue(cfg.get(key,widget.value()))
        self.yaw.setValue(cfg.get('initial_view',{}).get('yaw',0));self.pitch.setValue(cfg.get('initial_view',{}).get('pitch',25))
        self.framing_scope.setCurrentIndex(max(0,self.framing_scope.findData(cfg.get('framing_scope','group'))));self.framing_depth.setValue(cfg.get('framing_depth',1))
        self.save_stills.setChecked(cfg.get('save_stills',False));self.keep_diagnostics.setChecked(cfg.get('keep_diagnostics',False))
        self.loop.setChecked(cfg.get('loop',True));self.output.setText(cfg['output_dir'])
        self.refresh_groups();self.update_duration()

    def refresh_groups(self,*args):
        self.stop_preview()
        old=self.group.currentText();self.group.blockSignals(True);self.group.clear()
        names=list(dict.fromkeys(row[0] for i,row in enumerate(self.rows(self.inputs))
                                 if row[0] and self.inputs.item(i,0).checkState()!=Qt.Unchecked))
        self.group.addItems(names)
        count=sum(self.inputs.item(row,0).checkState()!=Qt.Unchecked for row in range(self.inputs.rowCount()))
        self.selection_count.setText(f'選択中: {len(names)}グループ / {count}点群 — 作成する動画: {count}本')
        if old in names:self.group.setCurrentText(old)
        self.group.blockSignals(False);self.refresh_members()
        if not getattr(self,'_updating_tree',False):self.rebuild_tree()

    def refresh_members(self,*args):
        self.stop_preview()
        self.member.clear()
        self.member.addItems([row[1] for i,row in enumerate(self.rows(self.inputs)) if row[0]==self.group.currentText() and self.inputs.item(i,0).checkState()!=Qt.Unchecked])

    def rebuild_tree(self):
        self.tree.blockSignals(True);self.tree.clear()
        branches={}
        for row,(name,label,reference) in enumerate(self.rows(self.inputs)):
            group=next((g for g in self.config['groups'] if g['name']==name),{})
            path=group.get('scene_group_path') or [name]
            parent=self.tree.invisibleRootItem()
            for depth,part in enumerate(path):
                key=tuple(path[:depth+1])
                if key not in branches:
                    item=QTreeWidgetItem(parent,[part])
                    item.setFlags(item.flags()|Qt.ItemIsUserCheckable|Qt.ItemIsTristate)
                    branches[key]=item
                parent=branches[key]
            leaf=QTreeWidgetItem(parent,[label,reference])
            leaf.setData(0,Qt.UserRole,row)
            leaf.setFlags(leaf.flags()|Qt.ItemIsUserCheckable)
            leaf.setCheckState(0,self.inputs.item(row,0).checkState())
        self.tree.expandAll();self.tree.blockSignals(False)

    def tree_changed(self,*args):
        self.inputs.blockSignals(True)
        def sync(item):
            row=item.data(0,Qt.UserRole)
            if row is not None:self.inputs.item(row,0).setCheckState(item.checkState(0))
            for i in range(item.childCount()):sync(item.child(i))
        sync(self.tree.invisibleRootItem())
        self.inputs.blockSignals(False)
        self._updating_tree=True
        try:self.refresh_groups();self.update_duration()
        finally:self._updating_tree=False

    def select_all(self,checked):
        self.inputs.blockSignals(True)
        for row in range(self.inputs.rowCount()):
            self.inputs.item(row,0).setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self.inputs.blockSignals(False);self.refresh_groups();self.update_duration()

    def remove_selected_clouds(self):
        rows=set()
        def collect(item):
            row=item.data(0,Qt.UserRole)
            if row is not None:rows.add(row)
            for i in range(item.childCount()):collect(item.child(i))
        for item in self.tree.selectedItems():collect(item)
        self.inputs.blockSignals(True)
        for row in sorted(rows,reverse=True):self.inputs.removeRow(row)
        self.inputs.blockSignals(False);self.refresh_groups();self.update_duration()

    def update_duration(self,*args):
        try:
            cfg=self.current_config();path=camera_plan.build_path(cfg)
            self.duration.setText(f'共通経路 {path["interval_seconds"]:.2f}秒 / 動画 {path["video_seconds"]:.2f}秒 '
                                  f'/ {len(path["frames"])}フレーム（戻り区間を含む）')
        except (ValueError,KeyError,TypeError,OSError) as error:
            self.duration.setText(describe_error(error, '設定の検証'))

    @staticmethod
    def scene_text(item):
        return 'DB: '+' / '.join(item['scene_path'])

    def add_input_row(self,name,item,checked=True,warnings=()):
        self.append_row(self.inputs,[name,item['label'],self.scene_text(item) if 'scene_path' in item else item['path']])
        row=self.inputs.rowCount()-1
        self.inputs.item(row,2).setData(Qt.UserRole,dict(item))
        self.inputs.item(row,0).setFlags(self.inputs.item(row,0).flags()|Qt.ItemIsUserCheckable)
        self.inputs.item(row,0).setCheckState(Qt.Checked if checked else Qt.Unchecked)
        if warnings:
            self.inputs.item(row,0).setToolTip(' / '.join(warnings))
            self.inputs.item(row,2).setToolTip(' / '.join(warnings))

    def import_scene(self,selected=False):
        self.stop_preview()
        try:
            import pycc
            cc=pycc.GetGUIInstance()
            scopes=[obj.getUniqueID() for obj in cc.getSelectedEntities()] if selected else None
            if selected and not scopes:raise ValueError('CloudCompareのDB Treeで大グループまたは小グループを選択してください')
            groups,warnings=scene_groups.discover(cc.dbRootObject(),scopes)
            if not groups:raise UserError('撮影できる点群がありません。DB Treeを確認してください。')
            self.config['groups']=groups
            self.inputs.blockSignals(True);self.inputs.setRowCount(0)
            for group in groups:
                for item in group['inputs']:self.add_input_row(group['name'],item,group.get('enabled',True),group.get('warnings',[]))
            self.inputs.blockSignals(False)
            self.refresh_groups();self.update_duration()
            self.status.setText(f'DB Treeから{len(groups)}グループ・{sum(len(g["inputs"]) for g in groups)}点群を取り込みました。'
                                +' チェックを外したグループは撮影しません。'
                                + (f' 要確認: {len(warnings)}件（ファイルID不一致など）' if warnings else ''))
        except Exception as error:
            self.inputs.blockSignals(False);self.error(error, '点群の取り込み')

    def add_files(self):
        files,_=QFileDialog.getOpenFileNames(self,'点群を追加',str(self.path.parent),'点群 (*.ply *.pcd *.las *.laz *.xyz *.bin *.e57);;全ファイル (*)')
        name=self.group.currentText() or 'group_A'
        self.inputs.blockSignals(True)
        for filename in files:self.add_input_row(name,{'label':Path(filename).stem,'path':filename})
        self.inputs.blockSignals(False);self.refresh_groups()

    def choose_output(self):
        from c3capture.output_preferences import preferences,picker_start
        saved=preferences()
        start=picker_start(self.output.text().strip(),saved.value('last_output_dir',''),self.path.parent)
        path=QFileDialog.getExistingDirectory(self,'動画の保存先',start)
        if path:
            self.output.setText(path)
            saved.setValue('last_output_dir',path);saved.sync()

    def open_config(self):
        filename,_=QFileDialog.getOpenFileName(self,'設定を開く',str(self.path.parent),'JSON (*.json)')
        if filename:
            try:self.load_config(filename)
            except Exception as error:self.error(error)

    def save_as(self):
        try:
            self.stop_preview()
            cfg=self.current_config()
            filename,_=QFileDialog.getSaveFileName(self,'設定を別名で保存',str(self.path.parent/'capture_preset.json'),'JSON (*.json)')
            if not filename:return
            for group in cfg['groups']:
                for item in group['inputs']:
                    if 'scene_path' in item:continue
                    source=Path(item['path'])
                    if not source.is_absolute():source=self.path.parent/source
                    item['path']=str(source.resolve())
            output=Path(cfg['output_dir'])
            if not output.is_absolute():output=self.path.parent/output
            cfg['output_dir']=str(output.resolve())
            path=Path(filename)
            path.write_text(json.dumps(cfg,indent=2,ensure_ascii=False),encoding='utf-8')
            self.load_config(path)
            self.status.setText('保存しました: '+str(path))
        except Exception as error:self.error(error)

    def save_config(self):
        try:
            self.stop_preview();cfg=self.current_config()
            self.path.write_text(json.dumps(cfg,indent=2,ensure_ascii=False),encoding='utf-8')
            self.config=cfg;self.status.setText('保存しました: '+str(self.path));return True
        except Exception as error:self.error(error);return False

    def start_preview(self):
        import pycc
        self.stop_preview()
        if self.busy or getattr(pycc,'_codex_capture_running',False):return
        try:
            groups=camera_plan.validate_config(self.current_config(),self.path)
            group=next(g for g in groups if g['name']==self.group.currentText())
            self.preview=Preview(group,max(0,self.member.currentIndex()),groups)
            self.editor.setEnabled(False);self.group.setEnabled(False);self.member.setEnabled(False)
            self.render.setEnabled(False)
            self.started=time.monotonic();self.last_frame=-1
            self.timer.start(33);self.tick()
        except Exception as error:self.stop_preview();self.error(error, 'プレビュー')

    def tick(self):
        if self.preview is None:return
        try:
            settings=self.preview.settings
            frames=settings['path']['frames'];elapsed=time.monotonic()-self.started
            index=min(round(elapsed*settings['fps']),len(frames)-1)
            if index!=self.last_frame:
                image=self.preview.image(index)
                self.picture.setPixmap(QPixmap.fromImage(image).scaled(self.picture.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
                self.last_frame=index
                self.status.setText(f'プレビュー {index/settings["fps"]:.2f} / {settings["path"]["interval_seconds"]:.2f}秒')
            if index==len(frames)-1:self.stop_preview()
        except Exception as error:self.stop_preview();self.error(error, 'プレビュー')

    def stop_preview(self,*args):
        self.timer.stop()
        if self.preview is not None:
            self.preview.close();self.preview=None
        if hasattr(self,'editor'):
            self.editor.setEnabled(True);self.group.setEnabled(True);self.member.setEnabled(True)
            self.render.setEnabled(not self.busy)

    def set_last_output(self,result):
        folder=Path(result['output_directory'])
        groups=result.get('groups',[])
        if len(groups)==1:
            group=groups[0]
            folder=folder/(group if isinstance(group,str) else group['name'])
        self.last_output=folder
        self.open_output.setEnabled(True)
        self.open_output.setToolTip(str(folder))

    def open_last_output(self):
        if self.last_output is not None:
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_output))):
                self.error('フォルダを開けません: '+str(self.last_output))

    def render_video(self):
        if not self.save_config():return
        self.busy=True;self.setEnabled(False)
        try:
            capture_job=load_capture_job()
            result=capture_job.capture(self.path)
            from c3capture.output_preferences import preferences
            saved=preferences()
            path=Path(self.output.text().strip()).expanduser()
            if not path.is_absolute():path=self.path.parent/path
            saved.setValue('last_output_dir',str(path.resolve()));saved.sync()
            self.set_last_output(result)
            self.status.setText('撮影完了。実際の保存先: '+str(self.last_output))
        except Exception as error:self.error(error, '撮影')
        finally:self.busy=False;self.setEnabled(True)

    def error(self, error, operation='設定の読み込み・保存'):
        self.status.setText(describe_error(error, operation))
        show_error(error, operation, self)

    def reject(self):
        if self.busy:return
        self.stop_preview()
        super().reject()

    def closeEvent(self,event):
        if self.busy:event.ignore();return
        self.stop_preview();event.accept()


def show_viewer(config_path,import_scene=False):
    import pycc
    config_path=ensure_config(config_path)
    if pycc.GetGUIInstance() is None:raise RuntimeError('CloudCompareのGUIから開いてください')
    current=getattr(pycc,'_codex_capture_viewer',None)
    if current is not None and not isinstance(current,CaptureViewer):
        if current.busy:return current
        current.close();current=None
    if current is None or not current.isVisible():
        current=CaptureViewer(config_path)
        pycc._codex_capture_viewer=current
    if import_scene:current.import_scene(False)
    current.show();current.raise_();current.activateWindow()
    return current
