"""PySide6 standalone SDF model and related-resource extractor."""
import sys
import json
from pathlib import Path, PurePosixPath
from threading import Event

from PySide6.QtCore import Qt, QThread, Signal, QSettings, QUrl, QTimer
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,
    QFormLayout,QLineEdit,QPushButton,QLabel,QComboBox,QCheckBox,QFileDialog,QSplitter,
    QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QProgressBar,QPlainTextEdit,
    QMessageBox,QDialog,QDialogButtonBox,QListWidget,QListWidgetItem)

from sdf_browser_core import Catalog, Cancelled, archive_name, suffix
from sdf_asset_browser import preferred_models, model_label

PAGE_SIZE=100


class Task(QThread):
    result=Signal(object)
    error=Signal(str)
    progress=Signal(str,int,int)
    def __init__(self,fn,parent):
        super().__init__(parent);self.fn=fn;self.cancel=Event()
    def run(self):
        try:self.result.emit(self.fn(self.progress.emit,self.cancel.is_set))
        except Cancelled:self.error.emit('Cancelled')
        except Exception as exc:self.error.emit(str(exc))


def item(value):
    return QTableWidgetItem(str(value))


def table(headers):
    t=QTableWidget(0,len(headers));t.setHorizontalHeaderLabels(headers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.verticalHeader().hide();t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setStretchLastSection(True)
    return t


class Window(QMainWindow):
    def __init__(self):
        super().__init__();self.setWindowTitle('Snowdrop SDF Extractor');self.resize(1280,850)
        self.settings=QSettings('SnowdropTools','SDFExtractor')
        self.catalog=None;self.task=None;self.plan_data=None;self.result_entries=[];self.path_buttons=[];self.result_groups=[];self.page=0;self.group_plan=False
        central=QWidget();self.setCentralWidget(central);layout=QVBoxLayout(central)
        title=QLabel('Snowdrop SDF Extractor');title.setStyleSheet('font-size: 22px; font-weight: 600')
        layout.addWidget(title)
        layout.addWidget(QLabel('Browse models, discover related resources and extract a Blender-ready directory tree.'))
        form=QFormLayout();layout.addLayout(form)
        self.toc=QLineEdit(self.settings.value('toc',''));self.root=QLineEdit(self.settings.value('archives',''))
        self.output=QLineEdit(self.settings.value('output',''))
        self.open_button=QPushButton('Open / index SDF')
        form.addRow('Table of contents',self.path_row(self.toc,'Browse…',self.choose_toc,self.open_button))
        form.addRow('Archive directory',self.path_row(self.root,'Browse…',lambda:self.choose_dir(self.root)))
        form.addRow('Extract to',self.path_row(self.output,'Browse…',lambda:self.choose_dir(self.output)))
        self.open_button.clicked.connect(self.open_catalog)
        splitter=QSplitter(Qt.Orientation.Vertical);layout.addWidget(splitter,1)
        top=QWidget();tl=QVBoxLayout(top);tl.setContentsMargins(0,0,0,0);splitter.addWidget(top)
        searchbar=QHBoxLayout();tl.addLayout(searchbar)
        self.query=QLineEdit();self.query.setPlaceholderText('Search by name, e.g. Barbara, Rayman hair, Teensie 01');self.query.setClearButtonEnabled(True)
        self.kind=QComboBox()
        for name,ext in [('Characters (grouped)','characters'),('Named models (no map entities)','named_models'),('All models (.mmb)','.mmb'),('Legacy models (.bvm)','.bvm'),('Graph objects','.mgraphobject'),('Compounds','.mcompoundnode'),('Animation systems','.manimsys'),('Textures','.dds'),('All resources','')]:
            self.kind.addItem(name,ext)
        self.search_button=QPushButton('Search');searchbar.addWidget(self.query,1);searchbar.addWidget(self.kind);searchbar.addWidget(self.search_button)
        self.search_button.clicked.connect(self.search);self.query.returnPressed.connect(self.search)
        self.search_timer=QTimer(self);self.search_timer.setSingleShot(True);self.search_timer.setInterval(300)
        self.search_timer.timeout.connect(self.search)
        self.query.textChanged.connect(lambda _:self.search_timer.start() if self.kind.currentData()=='characters' and self.catalog and not self.task else None)
        self.kind.currentIndexChanged.connect(self.search)
        self.copy_parts=QPushButton('Copy selected archive details');self.copy_parts.clicked.connect(self.copy_selected_details);searchbar.addWidget(self.copy_parts)
        self.search_label=QLabel('Open a table of contents to begin.')
        pages=QHBoxLayout();tl.addLayout(pages);pages.addWidget(self.search_label,1)
        self.prev_page=QPushButton('Previous');self.next_page=QPushButton('Next')
        self.prev_page.clicked.connect(lambda:self.change_page(-1));self.next_page.clicked.connect(lambda:self.change_page(1))
        pages.addWidget(self.prev_page);pages.addWidget(self.next_page);self.has_next=False
        self.results=table(['Resource path','Availability','All source archives','Raw size'])
        self.results.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch);self.results.horizontalHeader().setStretchLastSection(False)
        tl.addWidget(self.results,1)
        self.results.doubleClicked.connect(lambda _:self.build_plan(prefer_main=True))
        options=QHBoxLayout();tl.addLayout(options)
        self.related=QCheckBox('Discover related files');self.related.setChecked(True)
        self.animations=QCheckBox('Include animation sets');self.animations.setChecked(False)
        self.bc1=QCheckBox('Allow provisional BC1');self.bc1.setChecked(True)
        self.mode=QComboBox()
        for name,key in [('DDS — highest mip','top'),('DDS — full mip chain','full'),('PNG — highest mip','png')]:self.mode.addItem(name,key)
        self.plan_button=QPushButton('Choose models / review extraction')
        self.main_button=QPushButton('Review main character');self.main_button.clicked.connect(lambda:self.build_plan(prefer_main=True))
        self.plan_button.clicked.connect(self.build_plan)
        for w in (self.related,self.animations,self.bc1,self.mode,self.plan_button,self.main_button):options.addWidget(w)
        bottom=QWidget();bl=QVBoxLayout(bottom);bl.setContentsMargins(0,0,0,0);splitter.addWidget(bottom)
        self.plan_label=QLabel('Extraction plan — select models above.');bl.addWidget(self.plan_label)
        self.plan_table=table(['Extract','Resource path','Status','Required archives','Missing archives','Reason'])
        self.plan_table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        bl.addWidget(self.plan_table,1)
        buttons=QHBoxLayout();bl.addLayout(buttons)
        self.all_button=QPushButton('Check all available');self.none_button=QPushButton('Uncheck all');self.extract_button=QPushButton('Extract checked files')
        self.all_button.clicked.connect(lambda:self.check_all(True));self.none_button.clicked.connect(lambda:self.check_all(False));self.extract_button.clicked.connect(self.extract)
        self.folder_button=QPushButton('Open output folder');self.folder_button.clicked.connect(self.open_output)
        self.database=QCheckBox('Build resource database');self.database.setChecked(True)
        self.database.setToolTip('Keep source bytes, decoded records and dependency candidates in snowdrop-resources.sqlite3')
        self.copy_plan=QPushButton('Copy archive report');self.copy_plan.clicked.connect(self.copy_plan_details)
        for w in (self.all_button,self.none_button,self.folder_button,self.database,self.copy_plan):buttons.addWidget(w)
        buttons.addStretch();buttons.addWidget(self.extract_button)
        self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.setMaximumBlockCount(1000);self.log.setMaximumHeight(110);layout.addWidget(self.log)
        status=QHBoxLayout();layout.addLayout(status);self.status=QLabel('Ready');self.progress=QProgressBar();self.progress.setValue(0)
        self.cancel_button=QPushButton('Cancel');self.cancel_button.clicked.connect(self.cancel_task)
        status.addWidget(self.status,1);status.addWidget(self.progress);status.addWidget(self.cancel_button)
        self.controls=[self.toc,self.root,self.output,self.open_button,self.query,self.kind,self.search_button,self.results,
                       self.related,self.animations,self.bc1,self.mode,self.plan_button,self.plan_table,self.all_button,self.none_button,self.extract_button,self.database,self.copy_parts,self.copy_plan,self.prev_page,self.next_page,self.main_button,*self.path_buttons]
        for w in (self.related,self.animations,self.bc1):w.toggled.connect(self.invalidate_plan)
        self.mode.currentIndexChanged.connect(self.refresh_options)
        self.bc1.toggled.connect(self.refresh_options)
        self.root.textChanged.connect(self.invalidate_catalog);self.toc.textChanged.connect(self.invalidate_catalog)
        self.set_idle()

    def path_row(self,edit,label,callback,extra=None):
        w=QWidget();l=QHBoxLayout(w);l.setContentsMargins(0,0,0,0);l.addWidget(edit,1)
        b=QPushButton(label);b.clicked.connect(callback);l.addWidget(b);self.path_buttons.append(b)
        if extra:l.addWidget(extra)
        return w

    def choose_toc(self):
        name,_=QFileDialog.getOpenFileName(self,'Open SDF table of contents',self.toc.text(),'SDF TOC (*.sdftoc);;All files (*)')
        if name:
            self.toc.setText(name);self.root.setText(str(Path(name).parent));self.open_catalog()

    def choose_dir(self,edit):
        name=QFileDialog.getExistingDirectory(self,'Choose directory',edit.text())
        if name:edit.setText(name)

    def invalidate_catalog(self,*_):
        if self.task:return
        if self.catalog:self.catalog.close();self.catalog=None
        self.results.setRowCount(0);self.result_entries=[];self.result_groups=[];self.page=0;self.has_next=False;self.invalidate_plan();self.set_idle()

    def invalidate_plan(self,*_):
        self.plan_data=None;self.plan_table.setRowCount(0);self.plan_label.setText('Extraction plan — find related files.')
        if not self.task:self.set_idle()

    def set_idle(self):
        busy=self.task is not None
        for w in self.controls:w.setEnabled(not busy)
        for w in (self.query,self.kind,self.search_button,self.results,self.plan_button,self.copy_parts):w.setEnabled(not busy and self.catalog is not None)
        for w in (self.plan_table,self.all_button,self.none_button,self.extract_button,self.copy_plan):w.setEnabled(not busy and self.plan_data is not None)
        self.prev_page.setEnabled(not busy and self.catalog is not None and self.page>0)
        self.next_page.setEnabled(not busy and self.catalog is not None and self.has_next)
        self.main_button.setVisible(self.kind.currentData()=='characters')
        self.main_button.setEnabled(not busy and self.catalog is not None and bool(self.result_groups))
        self.cancel_button.setEnabled(busy)

    def start(self,fn,done):
        if self.task:return
        self.task=Task(fn,self);self.task.progress.connect(self.update_progress)
        self.task.result.connect(done);self.task.error.connect(self.on_error)
        self.task.finished.connect(self.finished);self.set_idle();self.progress.setRange(0,0);self.task.start()

    def update_progress(self,message,current,total):
        self.status.setText(message);self.progress.setRange(0,total if total else 0)
        if total:self.progress.setValue(current)

    def on_error(self,message):
        self.log.appendPlainText(message);self.status.setText(message)
        if message!='Cancelled':QMessageBox.warning(self,'SDF extractor',message)

    def finished(self):
        task=self.task;self.task=None
        if task:task.deleteLater()
        self.progress.setRange(0,100);self.progress.setValue(0);self.set_idle()

    def cancel_task(self):
        if self.task:self.task.cancel.set();self.status.setText('Cancelling after current operation…')

    def open_catalog(self):
        if self.task:return
        toc=self.toc.text().strip();root=self.root.text().strip()
        if not toc:return
        self.invalidate_catalog();self.settings.setValue('toc',toc);self.settings.setValue('archives',root)
        self.start(lambda p,c:Catalog(toc,root or None,progress=p,cancel=c),self.loaded)

    def loaded(self,catalog):
        self.catalog=catalog;self.status.setText(f'{catalog.count:,} resources indexed')
        self.log.appendPlainText(f'Opened {catalog.toc} — {catalog.count:,} resources')
        if not self.catalog.characters(limit=1)[1]:self.kind.setCurrentIndex(1)
        self.page=0;self.fill_search()

    def search(self,*_):
        self.search_timer.stop()
        if self.catalog and not self.task:
            self.page=0;self.fill_search()

    def refresh_options(self,*_):
        self.invalidate_plan()
        if self.catalog and not self.task:self.fill_search()

    def change_page(self,delta):
        if self.catalog and not self.task and self.page+delta>=0:
            self.search_timer.stop();self.page+=delta;self.fill_search()

    def fill_search(self):
        self.invalidate_plan();self.catalog.parts.clear()
        mode=self.kind.currentData();text=self.query.text();offset=self.page*PAGE_SIZE
        self.result_entries=[];self.result_groups=[]
        self.results.setRowCount(0)
        if mode=='characters':
            groups,total=self.catalog.characters(text,offset,PAGE_SIZE)
            self.result_groups=groups;self.has_next=offset+len(groups)<total
            self.results.setHorizontalHeaderLabels(['Character','Models available','Native folder','Model count'])
            self.results.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
            self.results.setRowCount(len(groups))
            for i,group in enumerate(groups):
                entries=[self.catalog.resolve(path)[0] for path in group['paths']]
                ready=sum(self.catalog.inspect(e)['status']=='ready' for e in entries if e is not None)
                values=(group['name'],f'{ready}/{len(entries)}',group['root'],len(entries))
                for j,value in enumerate(values):
                    cell=item(value);cell.setToolTip(group['root']+'\n'+'\n'.join(group['paths']));self.results.setItem(i,j,cell)
            self.search_label.setText(f'{offset+1 if groups else 0}–{offset+len(groups)} of {total:,} characters · double-click for main character; choose models for variants')
        else:
            entries,self.has_next=self.catalog.search(text,'.mmb' if mode=='named_models' else mode,PAGE_SIZE,offset=offset,named_only=mode=='named_models')
            self.result_entries=entries
            self.results.setHorizontalHeaderLabels(['Resource path','Availability','All source archives','Raw size'])
            self.results.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            self.results.setRowCount(len(entries))
            for i,e in enumerate(entries):
                row=self.catalog.inspect(e,self.mode.currentData(),self.bc1.isChecked())
                values=(e.path,row['status'],', '.join(archive_name(p) for p in row['all_parts']),f"{row['raw_bytes']:,}")
                for j,value in enumerate(values):
                    cell=item(value);cell.setToolTip(self.archive_tooltip(row));self.results.setItem(i,j,cell)
            self.search_label.setText(f'Results {offset+1 if entries else 0}–{offset+len(entries)}'+(' · more available' if self.has_next else '')+' · Ctrl/Shift to select multiple')
        if self.results.rowCount():self.results.selectRow(0)
        self.set_idle()

    def choose_character_models(self,group):
        dialog=QDialog(self);dialog.setWindowTitle('Choose models — '+group['name']);dialog.resize(820,460)
        layout=QVBoxLayout(dialog)
        preferred=set(preferred_models(group['root'],group['paths']))
        layout.addWidget(QLabel('Main model and matching hair/clothes are preselected.' if preferred else 'Choose the model variant you want. No unambiguous base model was found.'))
        layout.addWidget(QLabel('Do not combine different costumes or shop variants unless you know their skeletons match.'))
        choices=QListWidget();layout.addWidget(choices,1)
        for path in sorted(group['paths'],key=lambda p:(p not in preferred,p)):
            e,_=self.catalog.resolve(path);row=self.catalog.inspect(e)
            entry=QListWidgetItem(model_label(path,preferred)+'  —  '+PurePosixPath(path).name+'  —  '+row['status'])
            entry.setData(Qt.ItemDataRole.UserRole,path)
            entry.setFlags(entry.flags()|Qt.ItemFlag.ItemIsUserCheckable)
            entry.setCheckState(Qt.CheckState.Checked if path in preferred else Qt.CheckState.Unchecked)
            entry.setToolTip(self.archive_tooltip(row));choices.addItem(entry)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        ok=buttons.button(QDialogButtonBox.StandardButton.Ok);ok.setText('Review extraction')
        def update(*_):
            ok.setEnabled(any(choices.item(i).checkState()==Qt.CheckState.Checked for i in range(choices.count())))
        choices.itemChanged.connect(update);update()
        buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addWidget(buttons)
        if dialog.exec()!=QDialog.DialogCode.Accepted:return []
        return [choices.item(i).data(Qt.ItemDataRole.UserRole) for i in range(choices.count()) if choices.item(i).checkState()==Qt.CheckState.Checked]

    def build_plan(self, prefer_main=False):
        if not self.catalog or self.task:return
        self.search_timer.stop()
        indices=self.results.selectionModel().selectedRows()
        if not indices:return
        group_mode=self.kind.currentData()=='characters'
        if group_mode:
            group=self.result_groups[indices[0].row()]
            selected=preferred_models(group['root'],group['paths']) if prefer_main else []
            if not selected:selected=self.choose_character_models(group)
        else:selected=[self.result_entries[i.row()].path for i in indices]
        if not selected:return
        options=dict(related=self.related.isChecked(),animations=self.animations.isChecked(),mode=self.mode.currentData(),bc1=self.bc1.isChecked())
        self.invalidate_plan();self.group_plan=group_mode
        self.start(lambda p,c:self.catalog.plan(selected,progress=p,cancel=c,**options),self.show_plan)

    def show_plan(self,plan):
        self.plan_data=plan;rows=plan['rows'];self.plan_table.setRowCount(len(rows))
        ready=0;checked=0
        selected=set(plan['selected'])
        for i,row in enumerate(rows):
            available=row['status']=='ready';ready+=available
            recommended=available and (not self.group_plan or suffix(row['path']) not in ('.mmb','.bvm') or row['path'] in selected)
            checked+=recommended
            cell=item('');cell.setFlags((cell.flags()|Qt.ItemFlag.ItemIsUserCheckable) if available else (cell.flags()&~Qt.ItemFlag.ItemIsEnabled))
            cell.setCheckState(Qt.CheckState.Checked if recommended else Qt.CheckState.Unchecked);self.plan_table.setItem(i,0,cell)
            values=(row['path'],row['status'],', '.join(archive_name(p) for p in row['parts']) or 'Unknown',', '.join(archive_name(p) for p in row['missing_parts']),'; '.join(row['reasons']))
            for j,value in enumerate(values,1):
                cell=item(value);cell.setToolTip(self.archive_tooltip(row)+'\n'+value);self.plan_table.setItem(i,j,cell)
        missing_selected=[r['path'] for r in rows if r['path'] in selected and r['status']!='ready']
        self.plan_label.setText(f'{checked:,} preselected / {ready:,} available / {len(rows):,} planned'+(' · other model variants unchecked' if self.group_plan else '')+(f' · WARNING: {len(missing_selected)} selected models unavailable' if missing_selected else ''))
        self.status.setText('Plan ready')
        for diagnostic in plan['diagnostics']:self.log.appendPlainText(diagnostic)

    def archive_tooltip(self,row):
        lines=[row['path'],row['status']]
        if row.get('diagnostic'):lines.append(row['diagnostic'])
        for c in row.get('chunks',[]):
            required='required' if c['required'] else 'not required' if c['required'] is False else 'requirement unknown'
            available='available' if c['available'] else 'unavailable'
            lines.append(f"#{c['index']} {c['archive']} @ {c['offset']:#x}, {c['stored_bytes']:,} stored bytes — {required}, {available}")
        return '\n'.join(lines)

    def copy_archive_rows(self,rows,mode):
        if not rows:return
        report={'schema':'snowdrop.archive_report/1','toc':str(self.catalog.toc),
                'texture_mode':mode,
                'source_archives':sorted({c['archive'] for r in rows for c in r.get('chunks',[])}),
                'required_archives':sorted({archive_name(p) for r in rows for p in r['parts']}),
                'missing_archives':sorted({archive_name(p) for r in rows for p in r['missing_parts']}),
                'resources':rows}
        QApplication.clipboard().setText(json.dumps(report,ensure_ascii=False,indent=2))
        self.status.setText(f'Copied archive report for {len(rows):,} resources')

    def copy_selected_details(self):
        if not self.catalog or self.task:return
        self.catalog.parts.clear()
        indices=self.results.selectionModel().selectedRows()
        if self.kind.currentData()=='characters':
            entries=[self.catalog.resolve(path)[0] for i in indices for path in self.result_groups[i.row()]['paths']]
        else:entries=[self.result_entries[i.row()] for i in indices]
        rows=[self.catalog.inspect(e,self.mode.currentData(),self.bc1.isChecked()) for e in entries if e is not None]
        self.copy_archive_rows(rows,self.mode.currentData())

    def copy_plan_details(self):
        if self.plan_data and not self.task:
            self.copy_archive_rows(self.plan_data['rows'],self.plan_data['texture_mode'])

    def check_all(self,checked):
        for i,row in enumerate(self.plan_data['rows']):
            self.plan_table.item(i,0).setCheckState(Qt.CheckState.Checked if checked and row['status']=='ready' else Qt.CheckState.Unchecked)

    def extract(self):
        if self.task or not self.plan_data:return
        chosen=[row['path'] for i,row in enumerate(self.plan_data['rows']) if self.plan_table.item(i,0).checkState()==Qt.CheckState.Checked]
        if not chosen:return
        if not self.output.text().strip():self.choose_dir(self.output)
        out=self.output.text().strip()
        if not out:return
        self.settings.setValue('output',out)
        database=self.database.isChecked()
        self.start(lambda p,c:self.catalog.extract(self.plan_data,chosen,out,database=database,progress=p,cancel=c),self.extracted)

    def extracted(self,result):
        manifest,path=result;rows=manifest['files']
        ok=sum(r['result']=='extracted' for r in rows)
        reused=sum(r['result']=='already present' for r in rows)
        failed=sum(r['result']=='failed' for r in rows)
        self.status.setText(f'{ok} extracted, {reused} already present (verified), {failed} failed'+(' — cancelled' if manifest['cancelled'] else ''))
        self.log.appendPlainText(str(path))
        if 'database_error' in manifest:
            self.log.appendPlainText(manifest['database_error'])
            self.status.setText(self.status.text()+' — resource database skipped')
            QMessageBox.warning(self,'Resource database skipped',manifest['database_error'])
        if 'resource_database' in manifest:
            self.log.appendPlainText('Resource database: '+str(path.parent/manifest['resource_database']))
            errors=[r for r in rows if r.get('database',{}).get('status') in ('database_error','decoder_error')]
            self.status.setText(self.status.text()+f'; {len(errors)} database/decoder errors')
            for r in errors:self.log.appendPlainText(r['path']+': '+r['database'].get('diagnostic',''))
        for row in rows:
            if row['result']=='failed':self.log.appendPlainText(row['path']+': '+row['error'])
        message=self.status.text()+'\n\nOutput folder:\n'+str(path.parent)+'\n\nManifest:\n'+str(path)
        if failed:
            message+='\n\n'+ '\n'.join(r['error'] for r in rows if r['result']=='failed')[:1200]
            QMessageBox.warning(self,'Extraction completed with errors',message)
        else:
            QMessageBox.information(self,'Extraction finished',message)

    def open_output(self):
        if self.output.text().strip() and Path(self.output.text()).is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.output.text()).resolve())))

    def closeEvent(self,event):
        if self.task:
            self.cancel_task();event.ignore();return
        if self.catalog:self.catalog.close()
        event.accept()


def main():
    app=QApplication(sys.argv);app.setApplicationName('Snowdrop SDF Extractor')
    w=Window();w.show();return app.exec()


if __name__=='__main__':sys.exit(main())
