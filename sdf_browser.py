"""PySide6 standalone SDF model and related-resource extractor."""
import sys
import json
from pathlib import Path
from threading import Event

from PySide6.QtCore import Qt, QThread, Signal, QSettings, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,
    QFormLayout,QLineEdit,QPushButton,QLabel,QComboBox,QCheckBox,QFileDialog,QSplitter,
    QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QProgressBar,QPlainTextEdit,
    QMessageBox)

from sdf_browser_core import Catalog, Cancelled, archive_name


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
        self.catalog=None;self.task=None;self.plan_data=None;self.result_entries=[];self.path_buttons=[]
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
        self.query=QLineEdit();self.query.setPlaceholderText('Search model or resource path (e.g. rayman, chr_teensie)')
        self.kind=QComboBox()
        for name,ext in [('Models (.mmb)','.mmb'),('Legacy models (.bvm)','.bvm'),('Graph objects','.mgraphobject'),('Compounds','.mcompoundnode'),('Animation systems','.manimsys'),('Textures','.dds'),('All resources','')]:
            self.kind.addItem(name,ext)
        self.search_button=QPushButton('Search');searchbar.addWidget(self.query,1);searchbar.addWidget(self.kind);searchbar.addWidget(self.search_button)
        self.search_button.clicked.connect(self.search);self.query.returnPressed.connect(self.search)
        self.copy_parts=QPushButton('Copy selected archive details');self.copy_parts.clicked.connect(self.copy_selected_details);searchbar.addWidget(self.copy_parts)
        self.search_label=QLabel('Open a table of contents to begin.');tl.addWidget(self.search_label)
        self.results=table(['Resource path','Availability','All source archives','Raw size'])
        self.results.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch);self.results.horizontalHeader().setStretchLastSection(False)
        tl.addWidget(self.results,1)
        self.results.doubleClicked.connect(lambda _:self.build_plan())
        options=QHBoxLayout();tl.addLayout(options)
        self.related=QCheckBox('Discover related files');self.related.setChecked(True)
        self.animations=QCheckBox('Include animation sets');self.animations.setChecked(False)
        self.bc1=QCheckBox('Allow provisional BC1');self.bc1.setChecked(True)
        self.mode=QComboBox()
        for name,key in [('DDS — highest mip','top'),('DDS — full mip chain','full'),('PNG — highest mip','png')]:self.mode.addItem(name,key)
        self.plan_button=QPushButton('Find related files')
        self.plan_button.clicked.connect(self.build_plan)
        for w in (self.related,self.animations,self.bc1,self.mode,self.plan_button):options.addWidget(w)
        bottom=QWidget();bl=QVBoxLayout(bottom);bl.setContentsMargins(0,0,0,0);splitter.addWidget(bottom)
        self.plan_label=QLabel('Extraction plan — select models above.');bl.addWidget(self.plan_label)
        self.plan_table=table(['Extract','Resource path','Status','Required archives','Missing archives','Reason'])
        self.plan_table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        bl.addWidget(self.plan_table,1)
        buttons=QHBoxLayout();bl.addLayout(buttons)
        self.all_button=QPushButton('Check available');self.none_button=QPushButton('Uncheck all');self.extract_button=QPushButton('Extract checked files')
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
                       self.related,self.animations,self.bc1,self.mode,self.plan_button,self.plan_table,self.all_button,self.none_button,self.extract_button,self.database,self.copy_parts,self.copy_plan,*self.path_buttons]
        for w in (self.related,self.animations,self.bc1):w.toggled.connect(self.invalidate_plan)
        self.mode.currentIndexChanged.connect(self.invalidate_plan)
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
        self.results.setRowCount(0);self.result_entries=[];self.invalidate_plan();self.set_idle()

    def invalidate_plan(self,*_):
        self.plan_data=None;self.plan_table.setRowCount(0);self.plan_label.setText('Extraction plan — find related files.')
        if not self.task:self.set_idle()

    def set_idle(self):
        busy=self.task is not None
        for w in self.controls:w.setEnabled(not busy)
        for w in (self.query,self.kind,self.search_button,self.results,self.plan_button,self.copy_parts):w.setEnabled(not busy and self.catalog is not None)
        for w in (self.plan_table,self.all_button,self.none_button,self.extract_button,self.copy_plan):w.setEnabled(not busy and self.plan_data is not None)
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
        self.fill_search()

    def search(self):
        if self.catalog and not self.task:self.fill_search()

    def fill_search(self):
        self.invalidate_plan()
        entries,truncated=self.catalog.search(self.query.text(),self.kind.currentData())
        self.result_entries=entries;self.results.setRowCount(len(entries))
        for i,e in enumerate(entries):
            row=self.catalog.inspect(e,self.mode.currentData(),self.bc1.isChecked())
            values=(e.path,row['status'],', '.join(archive_name(p) for p in row['all_parts']),f"{row['raw_bytes']:,}")
            for j,value in enumerate(values):
                cell=item(value);cell.setToolTip(self.archive_tooltip(row));self.results.setItem(i,j,cell)
        self.search_label.setText(f'{len(entries):,} results'+(' (limited; refine your search)' if truncated else '')+' — Ctrl/Shift to select multiple resources')
        if entries:self.results.selectRow(0)

    def build_plan(self):
        if not self.catalog or self.task:return
        selected=[self.result_entries[i.row()].path for i in self.results.selectionModel().selectedRows()]
        if not selected:return
        options=dict(related=self.related.isChecked(),animations=self.animations.isChecked(),mode=self.mode.currentData(),bc1=self.bc1.isChecked())
        self.invalidate_plan()
        self.start(lambda p,c:self.catalog.plan(selected,progress=p,cancel=c,**options),self.show_plan)

    def show_plan(self,plan):
        self.plan_data=plan;rows=plan['rows'];self.plan_table.setRowCount(len(rows))
        ready=0
        for i,row in enumerate(rows):
            available=row['status']=='ready';ready+=available
            cell=item('');cell.setFlags((cell.flags()|Qt.ItemFlag.ItemIsUserCheckable) if available else (cell.flags()&~Qt.ItemFlag.ItemIsEnabled))
            cell.setCheckState(Qt.CheckState.Checked if available else Qt.CheckState.Unchecked);self.plan_table.setItem(i,0,cell)
            values=(row['path'],row['status'],', '.join(archive_name(p) for p in row['parts']) or 'Unknown',', '.join(archive_name(p) for p in row['missing_parts']),'; '.join(row['reasons']))
            for j,value in enumerate(values,1):
                cell=item(value);cell.setToolTip(self.archive_tooltip(row)+'\n'+value);self.plan_table.setItem(i,j,cell)
        self.plan_label.setText(f'{ready:,} ready / {len(rows):,} planned — unavailable files listed, not extracted')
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
        rows=[self.catalog.inspect(self.result_entries[i.row()],self.mode.currentData(),self.bc1.isChecked())
              for i in self.results.selectionModel().selectedRows()]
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
        ok=sum(r['result']=='extracted' for r in rows);failed=sum(r['result']=='failed' for r in rows)
        self.status.setText(f'{ok} extracted, {failed} failed'+(' — cancelled' if manifest['cancelled'] else ''))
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
        QMessageBox.information(self,'Extraction finished',self.status.text()+'\n\nManifest:\n'+str(path))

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
