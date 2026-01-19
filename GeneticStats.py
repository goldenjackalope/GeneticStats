import wx
import wx.grid as gridlib
import wx.dataview as dv
import pandas as pd
import os
import wx.adv
import numpy as np
from version import APP_NAME, APP_VERSION, PROJECT_FORMAT_VERSION
import pickle
import math
import re
from typing import List, Optional, Dict, Any
from pathlib import Path

class Tabela(wx.grid.Grid):
    def __init__(self, parent, dataframe):
        super().__init__(parent)
        self.dataframe = dataframe
        self.CreateGrid(dataframe.shape[0], dataframe.shape[-1])
        for col in range(dataframe.shape[1]):
            self.SetColLabelValue(col, str(dataframe.columns[col]))
        for row in range(dataframe.shape[0]):
            for col in range(dataframe.shape[1]):
                value = str(dataframe.iat[row, col])
                self.SetCellValue(row, col, value)

class IDOptionsDlg(wx.Dialog):
    def __init__(self, parent, example_id="AUS_01"):
        super().__init__(parent, title="ID Parsing Options")
        main_sizer = wx.BoxSizer(wx.VERTICAL)
        #separator
        sep_row = wx.BoxSizer(wx.HORIZONTAL)
        sep_row.Add(wx.StaticText(self, label="Separator:"), 0, wx.ALL | wx.CENTER, 5)
        self.sep_ctrl = wx.TextCtrl(self, value="_", size=(70, -1))
        sep_row.Add(self.sep_ctrl, 0, wx.ALL, 5)
        main_sizer.Add(sep_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        #dinamic box
        self.dynamic_sizer = wx.BoxSizer(wx.VERTICAL)
        main_sizer.Add(self.dynamic_sizer, 1, wx.ALL | wx.EXPAND, 10)
        self.build_dynamic(example_id, "_")
        btn_row = wx.BoxSizer(wx.HORIZONTAL)
        ok_btn = wx.Button(self, wx.ID_OK)
        cancel_btn = wx.Button(self, wx.ID_CANCEL)
        btn_row.Add(ok_btn, 0, wx.ALL, 5)
        btn_row.Add(cancel_btn, 0, wx.ALL, 5)
        main_sizer.Add(btn_row, 0, wx.ALIGN_CENTER | wx.BOTTOM, 10)
        self.SetSizer(main_sizer)
        self.Fit()
        self.sep_ctrl.Bind(wx.EVT_TEXT, lambda evt: self.build_dynamic(example_id, self.sep_ctrl.GetValue()))
        ok_btn.Bind(wx.EVT_BUTTON, self.on_ok)
        self.result = None

    def build_dynamic(self, example_id, sep):
        #delete old vidgets
        for child in self.dynamic_sizer.GetChildren():
            win = child.GetWindow()
            if win:
                win.Destroy()
        #split ID
        try:
            parts = example_id.split(sep) if sep else [example_id]
        except Exception:
            parts = [example_id]
        header = wx.StaticText(self, label=f"ID split into {len(parts)} parts:")
        header.SetFont(wx.Font(10, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD))
        self.dynamic_sizer.Add(header, 0, wx.ALL, 5)
        for i, p in enumerate(parts):
            self.dynamic_sizer.Add(
                wx.StaticText(self, label=f"  Part {i+1}: {p}"),
                0,
                wx.LEFT | wx.BOTTOM,
                15
            )
        #choices
        choices = [f"Part {i+1}: {p}" for i, p in enumerate(parts)]

        #Individual
        self.dynamic_sizer.Add(wx.StaticText(self, label="Individual part:"), 0, wx.TOP | wx.LEFT, 5)
        self.ind_choice = wx.Choice(self, choices=choices)
        self.ind_choice.SetSelection(1 if len(parts) > 1 else 0)
        self.dynamic_sizer.Add(self.ind_choice, 0, wx.ALL | wx.EXPAND, 5)
        #Population
        self.dynamic_sizer.Add(wx.StaticText(self, label="Population part:"), 0, wx.TOP | wx.LEFT, 5)
        self.pop_choice = wx.Choice(self, choices=choices)
        self.pop_choice.SetSelection(0)
        self.dynamic_sizer.Add(self.pop_choice, 0, wx.ALL | wx.EXPAND, 5)

        self.Layout()
        self.Fit()

    def on_ok(self, event):
        self.result = {
            "separator": self.sep_ctrl.GetValue(),
            "individual_part": self.ind_choice.GetSelection(),
            "population_part": self.pop_choice.GetSelection(),
        }
        self.EndModal(wx.ID_OK)

class ExportTabsDialog(wx.Dialog):
    def __init__(self, parent, tab_names):
        super().__init__(parent, title="Export selected tabs", size=(350, 400))
        main_sizer = wx.BoxSizer(wx.VERTICAL)
        info = wx.StaticText(self, label="Select tabs to export:")
        info.SetFont(wx.Font(10, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD))
        main_sizer.Add(info, 0, wx.ALL, 10)
        self.checklist = wx.CheckListBox(self, choices=tab_names)
        main_sizer.Add(self.checklist, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        btn_row = wx.BoxSizer(wx.HORIZONTAL)
        select_all_btn = wx.Button(self, label="Select all")
        btn_row.Add(select_all_btn, 0, wx.ALL, 5)
        btn_row.AddStretchSpacer()
        ok_btn = wx.Button(self, wx.ID_OK)
        cancel_btn = wx.Button(self, wx.ID_CANCEL)
        btn_row.Add(ok_btn, 0, wx.ALL, 5)
        btn_row.Add(cancel_btn, 0, wx.ALL, 5)
        main_sizer.Add(btn_row, 0, wx.EXPAND | wx.ALL, 5)
        self.SetSizer(main_sizer)
        select_all_btn.Bind(wx.EVT_BUTTON, self.on_select_all)

    def on_select_all(self, event):
        for i in range(self.checklist.GetCount()):
            self.checklist.Check(i, True)

    def get_selected_tabs(self):
        return [
            self.checklist.GetString(i)
            for i in range(self.checklist.GetCount())
            if self.checklist.IsChecked(i)
        ]

class MainFrame(wx.Frame):
    def __init__(self, parent, title):
        super().__init__(parent, title=f"{APP_NAME} {APP_VERSION}", size=(1000,700))
        #main panel
        self.panel = wx.Panel(self)
        self.main_sizer = wx.BoxSizer(wx.VERTICAL)
        self.panel.SetSizer(self.main_sizer)
        self.grid_placeholder = wx.Panel(self.panel)
        gp_sizer = wx.BoxSizer(wx.VERTICAL)
        self.grid_placeholder.SetSizer(gp_sizer)
        #notebook
        self.data_notebook = wx.Notebook(self.grid_placeholder)
        gp_sizer.Add(self.data_notebook, 1, wx.EXPAND)
        self.data_notebook.Bind(wx.EVT_MIDDLE_DOWN, self.on_middle_click_tab)
        #close w/o confirmation
        accel_tbl = wx.AcceleratorTable([
            (wx.ACCEL_CTRL, ord('W'), wx.ID_CLOSE)
        ])
        self.SetAcceleratorTable(accel_tbl)
        self.Bind(wx.EVT_MENU, self.close_current_tab, id=wx.ID_CLOSE)
        #placeholder
        self.placeholder = wx.StaticText(
            self.grid_placeholder, label="No data. Try opening a file."
        )
        self.placeholder.SetForegroundColour(wx.Colour(150,150,150))
        self.placeholder.Hide()
        gp_sizer.Add(self.placeholder, 0, wx.ALIGN_CENTER | wx.TOP, 20)
        self.main_sizer.Add(self.grid_placeholder, 1, wx.EXPAND | wx.ALL, 10)
        #cache
        self.dataframe = None
        self.allele_count_df = None
        self.allele_freq_df = None
        self.Na_df = None
        self.He_df = None
        self.Ho_df = None
        self.PIC_df = None
        self.genetic_summary_df = None
        self.allelic_richness_df = None
        self.Fis_df = None
        self.Fst_df = None
        self.Fit_df = None
        self.global_fst_df = None
        self.genepop_Fst_df = None
        self.genepop_global_Fst_df = None
        self.genepop_HWE_df = None
        self.genepop_global_HWE_df = None
        self.genepop_hw_df = None
        self.genepop_hw_global = None
        self.opened_file_path = None
        self.init_menu()
        self.Centre()
        self.Show()
        self.Bind(wx.EVT_CLOSE, self.on_exit)


    def on_close_all_ex_prot(self, event):
        dlg = wx.MessageDialog(
            self,
            "Close all tabs except protected ones?",
            "Confirm",
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION
        )
        if dlg.ShowModal() != wx.ID_YES:
            dlg.Destroy()
            return
        dlg.Destroy()
        notebook = self.data_notebook
        for idx in range(notebook.GetPageCount() -1,-1,-1):
            title = notebook.GetPageText(idx)
            if not self.is_tab_protected(title):
                notebook.DeletePage(idx)
                
    def close_current_tab(self, event):
        notebook = self.data_notebook
        idx = notebook.GetSelection()
        if idx == wx.NOT_FOUND:
            return
        title=notebook.GetPageText(idx)
        notebook.DeletePage(idx)
    	
    def on_middle_click_tab(self, event):
        notebook = self.data_notebook
        pos = event.GetPosition()
        idx, flags = notebook.HitTest(pos)
        if idx != wx.NOT_FOUND:
            title = notebook.GetPageText(idx)
            if title in ("Genotypes"):
                return
            notebook.DeletePage(idx)
            return
        event.Skip()

    def df_to_grid(self, df, parent):
        grid = gridlib.Grid(parent)
        grid.CreateGrid(len(df), len(df.columns))

        #set headers
        for c, colname in enumerate(df.columns):
            grid.SetColLabelValue(c, str(colname))

        #fill in the details
        for r in range(len(df)):
            for c in range(len(df.columns)):
                val = df.iat[r, c]
                grid.SetCellValue(r, c, "" if pd.isna(val) else str(val))

        grid.AutoSizeColumns()
        return grid

    def add_dataframe_tab(self, df: pd.DataFrame, title: str):
        panel = wx.Panel(self.data_notebook)
        sizer = wx.BoxSizer(wx.VERTICAL)

        grid = self.df_to_grid(df, panel)
        sizer.Add(grid, 1, wx.EXPAND)

        panel.SetSizer(sizer)
        self.notebook.AddPage(panel, title)

    def init_menu(self):
        menubar = wx.MenuBar()
        file_menu = wx.Menu()
        open_item = file_menu.Append(wx.ID_ANY, "&Open\tCtrl+O", "Open file Exel/CSV")
        open_project = file_menu.Append(wx.ID_ANY, "Continue analyses")
        save_project = file_menu.Append(wx.ID_ANY, "Save analyses")

        export_menu = wx.Menu()
        export_active = export_menu.Append(wx.ID_SAVE, "&Save current tab\tCtrl+S", "Save current tab to file")
        export_selected = export_menu.Append(wx.ID_ANY,"Export selected tabs\tCtrl+Shift+S")
        export_structure_item = export_menu.Append(wx.ID_ANY, "Export to Structure\tCtrl+E")
        export_summary_item = export_menu.Append(wx.ID_ANY, "Export genetic summary")
        self.Bind(wx.EVT_MENU, self.on_export_active_tab, export_active)
        self.Bind(wx.EVT_MENU, self.on_export_selected_tabs, export_selected)
        self.Bind(wx.EVT_MENU, self.on_export_structure, export_structure_item)
        self.Bind(wx.EVT_MENU, self.on_export_genetic_summary, export_summary_item)
        file_menu.AppendSubMenu(export_menu, "Export")

        exit_item = file_menu.Append(wx.ID_EXIT, "&Exit\tCtrl+X", "Close window")
        menubar.Append(file_menu, "&File")
        self.SetMenuBar(menubar)
        self.Bind(wx.EVT_MENU, self.on_open_file, open_item)
        self.Bind(wx.EVT_MENU, self.on_load_project, open_project)
        self.Bind(wx.EVT_MENU, self.on_save_project, save_project)
        self.Bind(wx.EVT_MENU, self.on_menu_close, exit_item)

        edit_menu = wx.Menu()
        close_tab_items = edit_menu.Append(wx.ID_CLOSE, "Close current tab\tCtrl+W")
        self.Bind(wx.EVT_MENU, self.close_current_tab, close_tab_items)
        close_all_pages = edit_menu.Append(wx.ID_ANY, "Close all tabs except protected\tCtrl+Shift+W")
        reset_grid = edit_menu.Append(wx.ID_ANY, "Reset data")

        analysis_menu = wx.Menu()
        allele_count = analysis_menu.Append(wx.ID_ANY, "Import summary (alleles count by population)")
        summary_item = analysis_menu.Append(wx.ID_ANY, "Genetic summary (Na, He, Ho, PIC, AR)")
        simple_f_stat = analysis_menu.Append(wx.ID_ANY, "Simple F-statistics")

        single_analysis_menu = wx.Menu()
        allele_freq = single_analysis_menu.Append(wx.ID_ANY, "Allele frequencies")
        na_by_pop = single_analysis_menu.Append(wx.ID_ANY, "Number of alleles (Na)")
        He_by_pop = single_analysis_menu.Append(wx.ID_ANY, "Expected heterozygosity (He)")
        Ho_by_pop = single_analysis_menu.Append(wx.ID_ANY, "Observed heterozygosity (Ho)")
        pic_item = single_analysis_menu.Append(wx.ID_ANY, "PIC")
        ar_item = single_analysis_menu.Append(wx.ID_ANY, "Allelic richness (AR)")
        analysis_menu.AppendSubMenu(single_analysis_menu, "Single analyses")

        menubar.Append(edit_menu, "&Edit")
        self.Bind(wx.EVT_MENU, self.on_close_all_ex_prot, close_all_pages)
        self.Bind(wx.EVT_MENU, self.on_clear, reset_grid)

        menubar.Append(analysis_menu, "&Analyses")
        self.Bind(wx.EVT_MENU, self.on_allele_count_by_pop, allele_count)
        self.Bind(wx.EVT_MENU, self.on_allele_freq, allele_freq)
        self.Bind(wx.EVT_MENU, self.on_Na_by_pop, na_by_pop)
        self.Bind(wx.EVT_MENU, self.on_expected_het, He_by_pop)
        self.Bind(wx.EVT_MENU, self.on_observed_het, Ho_by_pop)
        self.Bind(wx.EVT_MENU, self.on_pic, pic_item)
        self.Bind(wx.EVT_MENU, self.on_genetic_summary, summary_item)
        self.Bind(wx.EVT_MENU, self.on_allelic_richness, ar_item)
        self.Bind(wx.EVT_MENU, self.on_f_statistics, simple_f_stat)

        genepop_menu = wx.Menu()
        menubar.Append(genepop_menu, "&Genepop")
        genepop_export = genepop_menu.Append(wx.ID_ANY, "Genepop export")
        self.Bind(wx.EVT_MENU, self.on_export_genepop, genepop_export)
        import_results_item = genepop_menu.Append(wx.ID_ANY, "Import Genepop results")
        self.Bind(wx.EVT_MENU, self.on_import_genepop_results, import_results_item)

        help_menu = wx.Menu()
        info_item = help_menu.Append(wx.ID_ABOUT, "&Info\tCtrl+I", "About")
        menubar.Append(help_menu, "&Help")
        self.Bind(wx.EVT_MENU, self.on_info_click, info_item)

    def show_table(self, dataframe: pd.DataFrame, title: str = "Data"):
        self.placeholder.Hide()
        panel = wx.Panel(self.data_notebook)
        panel.dataframe = dataframe
        sizer = wx.BoxSizer(wx.VERTICAL)
        grid = Tabela(panel, dataframe)
        sizer.Add(grid,1,wx.EXPAND)
        #column width in Structure summary
        if title == "Structure summary":
            grid.SetColSize(0, 200)
            grid.SetColSize(1, 300)
        panel.SetSizer(sizer)
        self.data_notebook.AddPage(panel, title)
        self.data_notebook.SetSelection(self.data_notebook.GetPageCount()-1)
        self.grid_placeholder.Layout()

    def detect_format(self, df: pd.DataFrame) -> str:
        if df is None or df.shape[1] < 2:
            raise ValueError("Could not detect file format")
        cols_low = [str(c).strip().lower() for c in df.columns]
        if df.shape[1] == 2 and ("population" in cols_low or "pop" in cols_low):
            return "meta_two_col"
        cols = [str(c) for c in df.columns]
        has_a1 = any(c.endswith("_A1") for c in cols)
        has_a2 = any(c.endswith("_A2") for c in cols)
        if has_a1 and has_a2:
            return "two_column"
        id_col = df.columns[0]
        if len(df) % 2 == 0:
            id_values = df[id_col].astype(str).tolist()
            two_row_pattern = True
            for i in range(0, len(id_values), 2):
                id1 = id_values[i]
                id2 = id_values[i + 1]
                if id1 == "nan":
                    two_row_pattern = False
                    break
                if not (id2 == "nan" or id2 == id1):
                    two_row_pattern = False
                    break
            if two_row_pattern:
                return "two_row"
        if df.shape[1] > 2:
            geno_cols = [str(c) for c in df.columns[1:]]
            base = [re.sub(r"\.\d+$", "", c) for c in geno_cols]  # strip .1 .2 ...
            if len(base) % 2 == 0 and all(base[i] == base[i + 1] for i in range(0, len(base), 2)):
                return "wide_paired"
        return "two_column"



    def procces_import(self, df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
        fmt = self.detect_format(df)
        if fmt == "meta_two_col":
            out = df.copy()
            out.columns = ["Individual", "Population"]
            return out
        if fmt == "two_column":
            out = df.copy()
            if "Individual" not in out.columns:
                out = out.rename(columns={out.columns[0]: "Individual"})
            return out
        if fmt == "wide_paired":
            df = df.copy()
            id_col = df.columns[0]
            geno_cols = list(df.columns[1:])
            out = pd.DataFrame()
            out["Individual"] = df[id_col].astype(str)
            for i in range(0, len(geno_cols), 2):
                locus_raw = str(geno_cols[i])
                locus = re.sub(r"\.\d+$", "", locus_raw)
                out[f"{locus}_A1"] = df[geno_cols[i]]
                out[f"{locus}_A2"] = df[geno_cols[i + 1]]
            return out
        if fmt == "two_row":
            df = df.reset_index(drop=True)
            id_col = df.columns[0]
            marker_cols = df.columns[1:]
            individuals = []
            data_rows = []
            for i in range(0, len(df), 2):
                row1 = df.iloc[i]
                row2 = df.iloc[i + 1]
                ind = str(row1[id_col])
                individuals.append(ind)
                genotype = {}
                for m in marker_cols:
                    genotype[f"{m}_A1"] = row1[m]
                    genotype[f"{m}_A2"] = row2[m]
                data_rows.append(genotype)
            out = pd.DataFrame(data_rows)
            out.insert(0, "Individual", individuals)
            return out
        raise ValueError("Could not detect file format")

    def on_open_file(self, event):
        self.on_clear(silent=True)
        wildcard = "Excel files (*.xlsx)|*.xlsx|CSV files (*.csv)|*.csv"
        dialog = wx.FileDialog(
            self,
            "Select file",
            wildcard=wildcard,
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
        )
        if dialog.ShowModal() != wx.ID_OK:
            dialog.Destroy()
            return
        path = dialog.GetPath()
        dialog.Destroy()
        ext = Path(path).suffix.lower()
        try:
            if ext == ".csv":
                df = pd.read_csv(path)
            elif ext == ".xlsx":
                df = pd.read_excel(path, engine="openpyxl")
            else:
                wx.MessageBox("Unsupported file format.", "Error", wx.ICON_ERROR)
                return
        except Exception as e:
            wx.MessageBox(f"Error while loading file:\n{e}", "Error", wx.ICON_ERROR)
            return
        try:
            df_processed = self.procces_import(df, cfg=None)
        except Exception as e:
            wx.MessageBox(f"Error while processing data:\n{e}", "Error", wx.ICON_ERROR)
            return
        if "Population" in df_processed.columns:
            try:
                self.show_table(df_processed, "Genotypes")
            except Exception as e:
                wx.MessageBox(f"Error displaying data:\n{e}", "Error", wx.ICON_ERROR)
                return
            self.opened_file_path = path
            self.dataframe = df_processed
            return
        try:
            example_id = str(df_processed.iloc[0]["Individual"])
        except Exception:
            example_id = ""
        dlg = IDOptionsDlg(self, example_id)
        sep = "_"
        ind_idx = 0
        pop_idx = 0
        if dlg.ShowModal() == wx.ID_OK:
            opts = dlg.result
            sep = opts["separator"]
            ind_idx = opts["individual_part"]
            pop_idx = opts["population_part"]
        dlg.Destroy()
        try:
            parts = df_processed["Individual"].astype(str).str.split(sep, expand=True)
            if parts.shape[1] <= max(ind_idx, pop_idx):
                wx.MessageBox(
                    "ID parsing failed: not enough parts after split.\n"
                    "Check separator and selected parts.",
                    "Error",
                    wx.ICON_ERROR
                )
                return
            if ind_idx == pop_idx:
                wx.MessageBox(
                    "Individual part and Population part cannot be the same.",
                    "Error",
                    wx.ICON_ERROR
                )
                return
            df_processed["Population"] = parts[pop_idx]
            df_processed["Individual"] = parts[ind_idx]
            cols = df_processed.columns.tolist()
            marker_cols = [c for c in cols if ("_A1" in c or "_A2" in c)]
            new_order = ["Individual", "Population"] + marker_cols
            df_processed = df_processed[new_order]
        except Exception as e:
            wx.MessageBox(f"Error parsing Individual IDs:\n{e}", "Error", wx.ICON_ERROR)
            return
        try:
            self.show_table(df_processed, "Genotypes")
        except Exception as e:
            wx.MessageBox(f"Error displaying data:\n{e}", "Error", wx.ICON_ERROR)
            return
        self.opened_file_path = path
        self.dataframe = df_processed

    def get_or_compute(self, attr_name: str, compute_func):
        value = getattr(self, attr_name, None)
        if value is None:
            value = compute_func()
            setattr(self, attr_name, value)
        return value

    def on_clear(self, event=None, silent = False):
        if self.dataframe is None and not silent:
            wx.MessageBox("No data to clear", "Info", wx.ICON_INFORMATION)
            return
        if not silent:
            dialog = wx.MessageDialog(self,
                                    "Are you sure you want to reset all analyses and the dataframe? All changes will be lost.",
                                    "Reset confirmation",
                                    wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING)
            dialog.SetYesNoLabels("Yes", "No")
            result = dialog.ShowModal()
            dialog.Destroy()
            if result != wx.ID_YES:
                return
        #removing pages from a notebook
        page_count = self.data_notebook.GetPageCount()
        for i in range(page_count -1,-1,-1):
            self.data_notebook.DeletePage(i)
        self.placeholder.Show()
        self.dataframe = None
        self.grid_placeholder.Layout()
        self.panel.Layout()
        #clearing the cache
        self.dataframe = None
        self.allele_count_df = None
        self.allele_freq_df = None
        self.Na_df = None
        self.He_df = None
        self.Ho_df = None
        self.PIC_df = None
        self.genetic_summary_df = None
        self.allelic_richness_df = None
        self.Fis_df = None
        self.Fst_df = None
        self.global_fst_df = None
        self.genepop_Fst_df = None
        self.genepop_global_Fst_df = None
        self.genepop_HWE_df = None
        self.genepop_global_HWE_df = None
        self.genepop_hw_df = None
        self.genepop_hw_global = None
        if not silent:
            wx.MessageBox("Workspace cleared", "Success", wx.ICON_INFORMATION)

    def save_dataframe(self, df: pd.DataFrame, path: str):
        ext = os.path.splitext(path)[1].lower()
        if ext == ".csv":
            df.to_csv(path, index=False)
        elif ext == ".xlsx":
            df.to_excel(path, index=False)
        elif ext == ".prn":
            df.to_csv(path, index=False, sep=" ")
        else:
            raise ValueError("Unsupported file format")

    def save_with_dialog(self, df: pd.DataFrame, default_name: str = ""):
        wildcard = (
            "Excel files (*.xlsx)|*.xlsx|"
            "CSV files (*.csv)|*.csv"
        )
        dialog = wx.FileDialog(
            self,
            "Save file",
            wildcard=wildcard,
            defaultFile=default_name,
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        if dialog.ShowModal() == wx.ID_OK:
            path = dialog.GetPath()
            ext = os.path.splitext(path)[1].lower()
            if ext == "":
                ext_map = {0: ".xlsx", 1: ".csv"}
                path += ext_map.get(dialog.GetFilterIndex(), "")
            try:
                self.save_dataframe(df, path)
                wx.MessageBox("The data has been saved", "Success", wx.ICON_INFORMATION)
            except Exception as e:
                wx.MessageBox(f"Error while saving:\n{e}", "Error", wx.ICON_ERROR)
        dialog.Destroy()

    def on_export_active_tab(self, event):
        notebook = self.data_notebook
        if notebook.GetPageCount() == 0:
            wx.MessageBox("No tabs to export", "Error", wx.ICON_ERROR)
            return
        idx = notebook.GetSelection()
        panel = notebook.GetPage(idx)
        title = notebook.GetPageText(idx)
        if not hasattr(panel, "dataframe"):
            wx.MessageBox("This tab cannot be exported", "Error", wx.ICON_ERROR)
            return
        df = panel.dataframe
        safe_title = title.lower().replace(" ", "_")
        default_name = f"{safe_title}.xlsx"
        self.save_with_dialog(df, default_name=default_name)

    def on_export_selected_tabs(self, event):
        notebook = self.data_notebook
        if notebook.GetPageCount() == 0:
            wx.MessageBox("No tabs to export", "Error", wx.ICON_ERROR)
            return
        #only tabs with dataframes
        tabs = []
        tab_map = {}
        for i in range(notebook.GetPageCount()):
            panel = notebook.GetPage(i)
            title = notebook.GetPageText(i)
            if hasattr(panel, "dataframe"):
                tabs.append(title)
                tab_map[title] = panel.dataframe
        if not tabs:
            wx.MessageBox("No exportable tabs found", "Error", wx.ICON_ERROR)
            return
        dlg = ExportTabsDialog(self, tabs)
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        selected_tabs = dlg.get_selected_tabs()
        dlg.Destroy()
        if not selected_tabs:
            wx.MessageBox("No tabs selected", "Info", wx.ICON_INFORMATION)
            return
        dialog = wx.FileDialog(
            self,
            "Save Excel file",
            wildcard="Excel files (*.xlsx)|*.xlsx",
            defaultFile="analysis_results.xlsx",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        if dialog.ShowModal() != wx.ID_OK:
            dialog.Destroy()
            return
        path = dialog.GetPath()
        dialog.Destroy()
        try:
            with pd.ExcelWriter(path) as writer:
                for title in selected_tabs:
                    df = tab_map[title]
                    sheet_name = self._safe_excel_sheet_name(title)
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
            wx.MessageBox("Selected tabs exported successfully", "Success", wx.ICON_INFORMATION)
        except Exception as e:
            wx.MessageBox(f"Error while exporting:\n{e}", "Error", wx.ICON_ERROR)
    def _safe_excel_sheet_name(self, name: str) -> str:
        invalid = ['[', ']', ':', '*', '?', '/', '\\']
        for ch in invalid:
            name = name.replace(ch, "_")
        return name[:31]

    #saving and loading the analysis status
    def collect_project_state(self) -> dict:
        return {
            "version": APP_VERSION,
            "project_format_version": PROJECT_FORMAT_VERSION,
            "dataframe": self.dataframe,
            "results": {
                "allele_count_df": self.allele_count_df,
                "allele_freq_df": self.allele_freq_df,
                "Na_df": self.Na_df,
                "He_df": self.He_df,
                "Ho_df": self.Ho_df,
                "PIC_df": self.PIC_df,
                "genetic_summary_df": self.genetic_summary_df,
                "allelic_richness_df": self.allelic_richness_df,
                "Fis_df": self.Fis_df,
                "Fst_df": self.Fst_df,
                "global_fst_df": self.global_fst_df,
                "genepop_Fst_df": self.genepop_Fst_df,
                "genepop_global_Fst_df": self.genepop_global_Fst_df,
                "genepop_HWE_df": self.genepop_HWE_df,
                "genepop_global_HWE_df": self.genepop_global_HWE_df,
                "genepop_hw_df": self.genepop_hw_df,
                "genepop_global_hw_df": self.genepop_hw_global
            },
            "tabs": [
                (self.data_notebook.GetPageText(i), getattr(self.data_notebook.GetPage(i), "dataframe", None))
                for i in range(self.data_notebook.GetPageCount())
            ]
        }
    def save_project(self, path: str):
        state = self.collect_project_state()
        with open(path, "wb") as f:
            pickle.dump(state,f)
    def load_project(self, path: str):
        with open(path, "rb") as f:
            state = pickle.load(f)
        self.on_clear(silent=True)
        self.dataframe = state["dataframe"]
        results = state["results"]
        self.allele_count_df = results.get("allele_count_df")
        self.allele_freq_df = results.get("allele_freq_df")
        self.Na_df = results.get("Na_df")
        self.He_df = results.get("He_df")
        self.Ho_df = results.get("Ho_df")
        self.PIC_df = results.get("PIC_df")
        self.genetic_summary_df = results.get("genetic_summary_df")
        self.allelic_richness_df = results.get("allelic_richness_df")
        self.Fis_df = results.get("Fis_df")
        self.Fst_df = results.get("Fst_df")
        self.global_fst_df = results.get("global_fst_df")
        for title, df in state["tabs"]:
            if df is not None:
                self.show_table(df, title)
    def on_load_project(self, event):
        wildcard = "Analyses files (*.inz)|*.inz"
        dialog = wx.FileDialog(
            self,
            "Continue analyses",
            wildcard=wildcard,
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
        )
        if dialog.ShowModal() == wx.ID_OK:
            path = dialog.GetPath()
            try:
                self.load_project(path)
            except Exception as e:
                wx.MessageBox(f"Error while loading analyses:\n{e}", "Error", wx.ICON_ERROR)
        dialog.Destroy()
    def on_save_project(self, event):
        if self.dataframe is None:
            wx.MessageBox("No analyses to save", "Error", wx.ICON_ERROR)
            return
        wildcard = "Analyses files (*.inz)|*.inz"
        dialog = wx.FileDialog(
            self,
            "Save analyses",
            wildcard=wildcard,
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        if dialog.ShowModal() == wx.ID_OK:
            path = dialog.GetPath()
            if not path.lower().endswith(".inz"):
                path += ".inz"
            try:
                self.save_project(path)
                wx.MessageBox("Analyses saved successfully", "Success", wx.ICON_INFORMATION)
            except Exception as e:
                wx.MessageBox(f"Error while saving analyses:\n{e}", "Error", wx.ICON_ERROR)
        dialog.Destroy()

    def on_info_click(self, event):
        info = wx.adv.AboutDialogInfo()
        info.SetName("GeneticStats")
        info.SetVersion(APP_VERSION)
        info.SetDescription("A program for basic analysis of population genetics data.\n\n"
                            "The application reads data in single-column and double-column formats. Input data should be in the following format: individual and population IDs separated by a separator, locus names.\n"
                            "The program prepares input data for Structure and Genepop and reads selected analyses from Genepop.\n\n"
                            "Author: Piotr Szewczyk"
                            )
        wx.adv.AboutBox(info)

    def on_menu_close(self, event):
        self.Close()

    def on_exit(self, event):
        if not hasattr(self, 'dataframe') or self.dataframe is None or self.dataframe.empty:
            self.Destroy()
            return
        dialog = wx.MessageDialog(self,
                                  "Are you sure you want to close the program? Unsaved changes will be discarded.",
                                  "Close confirmation",
                                  wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING
                                  )
        dialog.SetYesNoLabels("Yes", "No")
        result = dialog.ShowModal()
        dialog.Destroy()
        if result == wx.ID_YES:
            self.Destroy()
        else:
            event.Veto()

#=======================================================ANALISES==========================================================
    #preparation and export of a file to structure
    def export_to_structure(self, df: pd.DataFrame, path: str):
        df_export = df.copy()
        df_export = df_export.fillna(-9)
        locus_cols = [c for c in df_export.columns if "_A1" in c or "_A2" in c]
        unique_loci = sorted({c.rsplit("_",1)[0] for c in locus_cols})
        num_loci = len(unique_loci)
        final_cols = ["Individual", "Population"] + locus_cols
        df_export = df_export[final_cols]

        try:
            df_export.to_csv(path, sep=" ", index=False, header=False)
        except Exception as e:
            wx.MessageBox(f"Error saving Structure file:\n{e}", "Error", wx.ICON_ERROR)
            return None

        summary={
            "Parameter": [
                "Number of individuals",
                "Number of loci",
                "Missing data code",
                "Number of populations",
                "Populations list",
                "Output file"
            ],
            "Value": [
                len(df_export),
                num_loci,
                -9,
                df_export["Population"].nunique(),
                ", ".join(sorted(df_export["Population"].unique())),
                path
            ]
        }
        summary_df = pd.DataFrame(summary)
        return summary_df

    def on_export_structure(self, event):
        if not hasattr(self, "dataframe") or self.dataframe is None:
            wx.MessageBox("No data to export.", "Error", wx.ICON_ERROR)
            return
        dialog = wx.FileDialog(
            self,
            "Save Structure file",
            wildcard="Structure file (*.str)|*.str",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        if dialog.ShowModal() != wx.ID_OK:
            dialog.Destroy()
            return
        path = dialog.GetPath()
        dialog.Destroy()
        summary_df = self.export_to_structure(self.dataframe, path)
        if summary_df is None:
            return
        self.show_table(summary_df, title="Structure summary")
        wx.MessageBox("Structure file exported successfully!", "Success", wx.ICON_INFORMATION)

    def allele_count_by_pop(self, df: pd.DataFrame) -> pd.DataFrame:
        records =[]
        allele_cols = [c for c in df.columns if c.endswith("_A1") or c.endswith("_A2")]
        #names of loci without _
        loci = sorted({c.rsplit("_", 1)[0] for c in allele_cols})
        for pop, pop_df in df.groupby("Population"):
            for locus in loci:
                cols = [f"{locus}_A1", f"{locus}_A2"]
                if not all(c in pop_df.columns for c in cols):
                    continue
                alleles = (
                    pop_df[cols]
                    .values
                    .ravel()
                    )
                #deletion -9
                alleles = [a for a in alleles if str(a) != "-9"]
                #counting
                counts = pd.Series(alleles).value_counts()
                for allele, count in counts.items():
                    records.append({
                        "Population": pop,
                        "Locus": locus,
                        "Allele": allele,
                        "Count": int(count)
                    })
        return pd.DataFrame(records)

    def on_allele_count_by_pop(self, event):
        if not hasattr(self, "dataframe") or self.dataframe is None:
            wx.MessageBox("No data loaded.", "Error", wx.ICON_ERROR)
            return
        counts = self.get_or_compute(
            "allele_count_df",
            lambda: self.allele_count_by_pop(self.dataframe)
        )
        self.show_table(counts, "Import summary")

    #frequency of alleles in the population
    def allele_freq_by_pop(self, df: pd.DataFrame) -> pd.DataFrame:
        freq_df = df.copy()
        totals = (
            freq_df
            .groupby(["Population", "Locus"])["Count"]
            .transform("sum")
        )
        freq_df["Frequency"] = freq_df["Count"] / totals
        freq_df["Freq. rounded"] = freq_df["Frequency"].round(3)
        return freq_df
    #handler
    def on_allele_freq(self, event):
        if not hasattr(self, "dataframe") or self.dataframe is None:
            wx.MessageBox("No data loaded.", "Error", wx.ICON_ERROR)
            return
        freqs = self.get_or_compute(
            "allele_freq_df",
            lambda: self.allele_freq_by_pop(
                self.get_or_compute(
                    "allele_count_df",
                    lambda: self.allele_count_by_pop(self.dataframe)
                )
            )
        )
        self.show_table(freqs, "Allele frequencies")

    #counting the number of alleles Na for each locus in each population
    def Na_by_pop(self, count_df: pd.DataFrame) -> pd.DataFrame:
        na_df = (
            count_df.groupby(["Population", "Locus"])["Allele"]
            .nunique()
            .reset_index(name="Na")
        )
        return na_df
    #handler
    def on_Na_by_pop(self, event):
        if self.dataframe is None:
            wx.MessageBox("No data loaded.", "Error", wx.ICON_ERROR)
            return
        na_df = self.get_or_compute(
            "Na_df",
            lambda: self.Na_by_pop(
                self.get_or_compute(
                    "allele_count_df",
                    lambda: self.allele_count_by_pop(self.dataframe)
                )
            )
        )
        self.show_table(na_df, "Number of alleles (Na)")

    #counting He for each locus in each pop
    def expected_het(self, freq_df: pd.DataFrame) -> pd.DataFrame:
        He_df = (
            freq_df
            .groupby(["Population", "Locus"])["Frequency"]
            .apply(lambda p:1-(p**2).sum())
            .reset_index(name="He")
        )
        return He_df
    #handler
    def on_expected_het(self, event):
        if self.dataframe is None:
            wx.MessageBox("No data loaded.", "Error", wx.ICON_ERROR)
            return
        He_df = self.get_or_compute(
            "He_df",
            lambda: self.expected_het(
                self.get_or_compute(
                    "allele_freq_df",
                    lambda: self.allele_freq_by_pop(
                        self.get_or_compute(
                            "allele_count_df",
                            lambda: self.allele_count_by_pop(self.dataframe)
                        )
                    )
                )
            )
        )
        self.show_table(He_df, "Expected heterozygosity (He)")

    #counting HO for each locus of each pop
    def observed_het(self, df: pd.DataFrame) -> pd.DataFrame:
        records = []
        allele_cols = [c for c in df.columns if c.endswith("_A1") or c.endswith("_A2")]
        loci = sorted({c.rsplit("_", 1)[0] for c in allele_cols})
        for pop, pop_df in df.groupby("Population"):
            for locus in loci:
                a1 = f"{locus}_A1"
                a2 = f"{locus}_A2"
                if a1 not in pop_df.columns or a2 not in pop_df.columns:
                    continue
                sub = pop_df[[a1,a2]]
                sub = sub.dropna()
                sub = sub[(sub[a1] != -9) & (sub[a2] != -9)] #usuwa -9
                if sub.empty:
                    continue
                heterozygotes = (sub[a1] != sub[a2]).sum()
                Ho = heterozygotes / len(sub)
                records.append({
                    "Population": pop,
                    "Locus": locus,
                    "Ho": Ho
                })
        return pd.DataFrame(records)
    #handler
    def on_observed_het(self, event):
        if self.dataframe is None:
            wx.MessageBox("No data loaded.", "Error", wx.ICON_ERROR)
            return
        Ho_df = self.get_or_compute(
            "Ho_df",
            lambda: self.observed_het(self.dataframe)
        )
        self.show_table(Ho_df, "Observed heterozygosity (Ho)")

    #PIC
    def pic(self, freq_df: pd.DataFrame) -> pd.DataFrame:
        def pic_from_freqs(p: pd.Series) -> float:
            p = p.dropna().astype(float).values
            if p.size == 0:
                return float("nan")
            sum_p2 = (p**2).sum()
            #suma po parach i<j
            p2 = p**2
            pair_sum = 0.0
            for i in range(len(p2)):
                for j in range(i+1, len(p2)):
                    pair_sum += 2.0 * p2[i] * p2[j]
            return 1.0 - sum_p2- pair_sum
        pic_df = (
            freq_df
            .groupby(["Population", "Locus"])["Frequency"]
            .apply(pic_from_freqs)
            .reset_index(name="PIC")
        )
        pic_df["PIC_4dp"] = pic_df["PIC"].round(4)
        return pic_df
    #handler
    def on_pic(self, event):
        if self.dataframe is None:
            wx.MessageBox("No data loaded.", "Error", wx.ICON_ERROR)
            return
        pic_df = self.get_or_compute(
            "PIC_df",
            lambda: self.pic(
                self.get_or_compute(
                    "allele_freq_df",
                    lambda: self.allele_freq_by_pop(
                        self.get_or_compute(
                            "allele_count_df",
                            lambda: self.allele_count_by_pop(self.dataframe)
                        )
                    )
                )
            )
        )
        self.show_table(pic_df, "PIC")

    #summary(Na,Ho,He,PIC)
    def genetic_summary(self) -> pd.DataFrame:
        na_df = self.get_or_compute(
            "Na_df",
            lambda: self.Na_by_pop(
                self.get_or_compute(
                    "allele_count_df",
                    lambda: self.allele_count_by_pop(self.dataframe)
                )
            )
        )
        he_df = self.get_or_compute(
            "He_df",
            lambda: self.expected_het(
                self.get_or_compute(
                    "allele_freq_df",
                    lambda: self.allele_freq_by_pop(
                        self.get_or_compute(
                            "allele_count_df",
                            lambda: self.allele_count_by_pop(self.dataframe)
                        )
                    )
                )
            )
        )
        ho_df = self.get_or_compute(
            "Ho_df",
            lambda: self.observed_het(self.dataframe)
        )
        pic_df = self.get_or_compute(
            "PIC_df",
            lambda: self.pic(
                self.get_or_compute(
                    "allele_freq_df",
                    lambda: self.allele_freq_by_pop(
                        self.get_or_compute(
                            "allele_count_df",
                            lambda: self.allele_count_by_pop(self.dataframe)
                        )
                    )
                )
            )
        )
        ar_dict = self.get_or_compute(
            "allelic_richness_df",
            lambda: self.handler_allelic_richness()
        )
        ar_df = self._allelic_richness_dict_to_df(ar_dict)
        summary = na_df.merge(he_df, on=["Population", "Locus"], how="left")
        summary = summary.merge(ho_df, on = ["Population", "Locus"], how="left")
        summary = summary.merge(pic_df[["Population", "Locus", "PIC"]], on=["Population", "Locus"], how="left")
        summary = summary.merge(ar_df, on = ["Population", "Locus"], how="left")
        summary["He"] = summary["He"].round(4)
        summary["Ho"] = summary["Ho"].round(4)
        summary["PIC"] = summary["PIC"].round(4)
        summary["AR"] = summary["AR"].round(4)
        summary = summary[summary["Locus"] != "Osobnik"]
        return summary
    #handler
    def on_genetic_summary(self, event):
        if self.dataframe is None:
            wx.MessageBox("No data loaded.", "Error", wx.ICON_ERROR)
            return
        summary_df = self.get_or_compute(
            "genetic_summary_df",
            lambda: self.genetic_summary()
        )
        self.show_table(summary_df, "Genetic summary")
    #export
    def on_export_genetic_summary(self, event):
        if self.dataframe is None:
            wx.MessageBox("No data loaded", "Error", wx.ICON_ERROR)
            return
        summary_df = self.get_or_compute(
            "genetic_summary_df",
            lambda: self.genetic_summary()
        )
        self.save_with_dialog(summary_df, default_name="genetic_summary")

    #df -> dict
    def _allele_count_df_to_nested_dict(self, df: pd.DataFrame):
        result = {}
        for (pop, locus), sub in df.groupby(["Population", "Locus"]):
            result.setdefault(pop, {})[locus] = {
                row["Allele"]: int(row["Count"])
                for _, row in sub.iterrows()
            }
        return result

    def _allelic_richness_dict_to_df(self, ar_dict):
        records=[]
        for pop, loci in ar_dict.items():
            for locus, ar in loci.items():
                records.append({
                    "Population": pop,
                    "Locus": locus,
                    "AR": ar
                })
        return pd.DataFrame(records)

    def allelic_richness_by_pop(self, allele_count_by_pop, per_locus_min = True):
        assert isinstance(allele_count_by_pop, dict), (
        f"allelic_richness_by_pop expects dict, got {type(allele_count_by_pop)}"
    )
        g_by_locus = {}
        if per_locus_min:
            for locus in next(iter(allele_count_by_pop.values())):
                Ns = []
                for pop in allele_count_by_pop:
                    counts = allele_count_by_pop[pop][locus]
                    Ns.append(sum(counts.values()))
                g_by_locus[locus] = min(Ns)
        else:
            Ns = []
            for pop in allele_count_by_pop:
                for locus in allele_count_by_pop[pop]:
                    Ns.append(sum(allele_count_by_pop[pop][locus].values()))
                g_global = min(Ns)
                for locus in next(iter(allele_count_by_pop.values())):
                    g_by_locus[locus] = g_global
        def log_comb(n,k):
            return math.lgamma(n+1) - math.lgamma(k+1) - math.lgamma(n-k+1)
        ar_by_pop = {}
        for pop, loci in allele_count_by_pop.items():
            ar_by_pop[pop] = {}
            for locus, allele_counts in loci.items():
                N = sum(allele_counts.values())
                g = g_by_locus[locus]
                if g == 0 or g > N:
                    ar_by_pop[pop][locus] = float("nan")
                    continue
                ar = 0.0
                for ni in allele_counts.values():
                    if N - ni >= g:
                        prob_absent = math.exp(
                            log_comb(N - ni, g) - log_comb(N, g)
                        )
                    else:
                        prob_absent = 0.0
                    ar += 1.0 - prob_absent
                ar_by_pop[pop][locus] = ar
        return ar_by_pop
    #handler
    def handler_allelic_richness(self, per_locus_min = True):
        allele_count_by_pop = self.get_or_compute(
            "allele_count_df",
            lambda: self.allele_count_by_pop(self.dataframe)
        )
        allele_count_by_pop = self._allele_count_df_to_nested_dict(self.allele_count_df)
        ar = self.get_or_compute(
            "allelic_richness_df",
            lambda: self.allelic_richness_by_pop(
                allele_count_by_pop,
                per_locus_min=per_locus_min
            )
        )
        return ar

    def on_allelic_richness(self, event):
        if self.dataframe is None:
            wx.MessageBox("No data loaded.", "Error", wx.ICON_ERROR)
            return
        ar = self.handler_allelic_richness(per_locus_min=True)
        if ar is None:
            return
        ar_df = self._allelic_richness_dict_to_df(ar)
        ar_df["AR"] = ar_df["AR"].round(4)
        self.show_table(ar_df, "Allelic richness")

    def compute_fis(self, he_df: pd.DataFrame, ho_df:pd.DataFrame) -> pd.DataFrame:
        df = he_df.merge(
            ho_df,
            on=["Population", "Locus"],
            how="inner"
        )
        def fis_row(row):
            if row["He"] == 0 or pd.isna(row["He"]) or pd.isna(row["Ho"]):
                return float("nan")
            return 1.0 - (row["Ho"] / row["He"])
        df["Fis"] = df.apply(fis_row, axis=1)
        return df[["Population", "Locus", "Fis"]]

    def handler_fis(self):
        he_df = self.get_or_compute(
            "He_df",
            lambda: self.expected_het(
                self.get_or_compute(
                    "allele_freq_df",
                    lambda: self.allele_freq_by_pop(
                        self.get_or_compute(
                            "allele_count_df",
                            lambda: self.allele_count_by_pop(self.dataframe)
                        )
                    )
                )
            )
        )
        ho_df = self.get_or_compute("Ho_df", lambda: self.observed_het(self.dataframe))
        return self.get_or_compute(
            "Fis_df",
            lambda: self.compute_fis(he_df, ho_df)
        )
    #compute HT per locus from pooled allele frequencies
    def compute_ht(self, allele_count_df:pd.DataFrame) -> pd.DataFrame:
        records = []
        for locus, sub in allele_count_df.groupby("Locus"):
            allele_totals = sub.groupby("Allele")["Count"].sum()
            N = allele_totals.sum()
            if N == 0:
                ht = float("nan")
            else:
                freq = allele_totals/N
                ht = 1.0 - (freq ** 2).sum()
            records.append({
                "Locus": locus,
                "HT": ht
            })
        return pd.DataFrame(records)

    #returns pop × locus × N (number of gene copies)
    def compute_population_sizes(self, allele_count_df:pd.DataFrame) -> pd.DataFrame:
        df = allele_count_df.groupby(["Population", "Locus"])["Count"].sum().reset_index(name="N")
        return df

    def compute_fst(self, he_df, allele_count_df) -> pd.DataFrame:
        pop_sizes = self.compute_population_sizes(allele_count_df)
        hs_df = he_df.merge(
            pop_sizes,
            on=["Population", "Locus"],
            how="left"
        )
        hs_df = hs_df.dropna(subset=["He", "N"])
        hs_df["He_weighted"] = hs_df["He"] * hs_df["N"]
        hs = (
            hs_df
            .groupby("Locus", as_index=False)
            .agg(
                HS=("He_weighted", "sum"),
                N_total=("N", "sum")
            )
        )
        hs["HS"] = hs["HS"] / hs["N_total"]
        hs = hs[["Locus", "HS"]]
        ht_df = self.compute_ht(allele_count_df)
        fst_df = hs.merge(ht_df, on="Locus", how="inner")
        def fst_row(row):
            if row["HT"] == 0 or pd.isna(row["HT"]):
                return float("nan")
            return (row["HT"] - row["HS"]) / row["HT"]
        fst_df["Fst"] = fst_df.apply(fst_row, axis=1)
        return fst_df[["Locus", "Fst"]]

    def handler_fst(self):
        he_df = self.get_or_compute("He_df", self.expected_het)
        alelle_count_df = self.get_or_compute(
            "allele_count_df",
            lambda: self.allele_count_by_pop(self.dataframe)
        )
        return self.get_or_compute(
            "Fst_df",
            lambda: self.compute_fst(he_df, alelle_count_df)
        )

    def compute_fit(self, ho_df: pd.DataFrame, allele_count_df: pd.DataFrame) -> pd.DataFrame:
        ho_locus = (
            ho_df
            .groupby("Locus", as_index=False)["Ho"]
            .mean()
            .rename(columns={"Ho": "HO"})
        )
        ht_df = self.compute_ht(allele_count_df)
        fit_df = ho_locus.merge(ht_df, on="Locus", how="inner")
        def fit_row(row):
            if row["HT"] == 0 or pd.isna(row["HT"]) or pd.isna(row["HO"]):
                return float("nan")
            return (row["HT"] - row["HO"]) / row["HT"]
        fit_df["Fit"] = fit_df.apply(fit_row, axis=1)
        return fit_df[["Locus", "Fit"]]
    def handler_fit(self):
        ho_df = self.get_or_compute("Ho_df", lambda: self.observed_het(self.dataframe))
        allele_count_df = self.get_or_compute(
            "allele_count_df",
            lambda: self.allele_count_by_pop(self.dataframe)
        )
        return self.get_or_compute(
            "Fit_df",
            lambda: self.compute_fit(ho_df, allele_count_df)
        )

    def compute_global_fst(self, fst_df: pd.DataFrame) -> dict:
        values = fst_df["Fst"].dropna()
        if values.empty:
            return pd.DataFrame([{
                "Global Fst (mean)": float("nan"),
                "SD": float("nan"),
                "Number of loci": 0
            }])
        return pd.DataFrame([{
            "Global Fst (mean)": values.mean(),
            "SD": values.std(ddof=1),
            "Number of loci": len(values)
        }])
    def handler_global_fst(self):
        fst_df = self.get_or_compute(
            "Fst_df",
            lambda: self.handler_fst()
        )
        return self.get_or_compute(
            "global_fst_df",
            lambda: self.compute_global_fst(fst_df)
        )

    def show_f_statistics_window(self, fis_df, fst_df, fit_df):
        frame = wx.Frame(self, title="F-statistics", size=(800, 600))
        notebook = wx.Notebook(frame)
        panel_fis = wx.Panel(notebook)
        panel_fst = wx.Panel(notebook)
        panel_fit = wx.Panel(notebook)
        self.show_table(fis_df, "Fis", parent=panel_fis)
        self.show_table(fst_df, "Fst", parent=panel_fst)
        self.show_table(fit_df, "Fit", parent=panel_fit)
        notebook.AddPage(panel_fis, "Fis")
        notebook.AddPage(panel_fst, "Fst")
        notebook.AddPage(panel_fit, "Fit")
        frame.Show()

    def on_f_statistics(self, event):
        if self.dataframe is None:
            wx.MessageBox("No data loaded.", "Error", wx.ICON_ERROR)
            return
        fis_df = self.handler_fis()
        fst_df = self.handler_fst()
        fit_df = self.handler_fit()
        if fis_df is None or fis_df.empty:
            wx.MessageBox("Fis could not be computed.", "Error", wx.ICON_ERROR)
            return
        if fst_df is None or fst_df.empty:
            wx.MessageBox("Fst could not be computed.", "Error", wx.ICON_ERROR)
            return
        fis_df = fis_df.copy()
        fst_df = fst_df.copy()
        fit_df = fit_df.copy()
        fis_df["Fis"] = fis_df["Fis"].round(4)
        fst_df["Fst"] = fst_df["Fst"].round(4)
        fit_df["Fit"] = fit_df["Fit"].round(4)
        self.show_table(fis_df, "Fis (inbreeding coefficient)")
        self.show_table(fst_df, "Fst (population differentiation)")
        self.show_table(fit_df, "Fit")
        global_fst_df = self.handler_global_fst()
        global_fst_df["Global Fst (mean)"] = global_fst_df["Global Fst (mean)"].round(4)
        global_fst_df["SD"] = global_fst_df["SD"].round(4)
        self.show_table(global_fst_df, "Global Fst summary")

#==========================GENEPOP==============================

    def encode_genepop_genotype(self, a1, a2, allele_width=3):
        if pd.isna(a1) and pd.isna(a2):
            return "0" * (allele_width * 2)
        if pd.isna(a2):
            return f"{int(a1):0{allele_width}d}" + "0" * allele_width
        return f"{int(a1):0{allele_width}d}{int(a2):0{allele_width}d}"
    def convert_df_to_genepop(
            self,
            df: pd.DataFrame,
            individual_col="Individual",
            population_col="Population",
            allele_suffixes=("_A1", "_A2"),
            allele_width=3
    ):
        loci = sorted({
                col.replace(allele_suffixes[0], "")
                for col in df.columns
                if col.endswith(allele_suffixes[0])
        })
        genepop_data = {
            "loci": loci,
            "populations": {}
        }
        for pop, pop_df in df.groupby(population_col):
            individuals = []
            for _, row in pop_df.iterrows():
                indiv_id = str(row[individual_col])
                genotypes = []
                for locus in loci:
                    a1 = row[f"{locus}{allele_suffixes[0]}"]
                    a2 = row[f"{locus}{allele_suffixes[1]}"]
                    genotype = self.encode_genepop_genotype(a1,a2,allele_width=allele_width)
                    genotypes.append(genotype)
                individuals.append((indiv_id, genotypes))
            genepop_data["populations"][pop] = individuals
        return genepop_data
    def write_genepop_file(self, genepop_data, filepath, title="Genepop export"):
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(title + "\n")
            f.write(", ".join(l.replace(" ", "_") for l in genepop_data["loci"]) + "\n")
            for pop, individuals in genepop_data["populations"].items():
                f.write("Pop\n")
                for indiv_id, genotypes in individuals:
                    f.write(
                        f"{indiv_id} , " + " ".join(genotypes) + "\n"
                    )
    def on_export_genepop(self, event):
        if self.dataframe is None:
            wx.MessageBox("No data loaded.", "Error", wx.ICON_ERROR)
            return
        dialog = wx.FileDialog(
            self,
            "Save Genepop file",
            wildcard="Text files (*.txt)|*.txt",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        if dialog.ShowModal() != wx.ID_OK:
            dialog.Destroy()
            return
        path = dialog.GetPath()
        dialog.Destroy()
        genepop_data = self.convert_df_to_genepop(self.dataframe)
        self.write_genepop_file(genepop_data, path)

    def detect_genepop_file_type(self, lines: List[str]) -> Optional[str]:
        head = "".join(lines[:200])
        if "Allele frequency-based correlation" in head:
            return "FSTAT"
        if "Hardy-Weinberg" in head:
            return "HWE"
        return None

    def parse_fst(self, lines: List[str]) -> Dict[str, Any]:
        records = []
        global_row = None
        in_table = False
        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                continue
            if ("Locus" in line and "Fwc(is)" in line and "Fwc(st)" in line):
                in_table = True
                continue
            if in_table and set(line) == {"-"}:
                break
            if not in_table:
                continue
            if line.startswith("All:"):
                parts = line.replace("All:", "").split()
                try:
                    global_row = {
                        "Fis_genepop": float(parts[0]),
                        "Fst_genepop": float(parts[1]),
                        "Fit_genepop": float(parts[2]),
                    }
                except (ValueError, IndexError):
                    pass
                continue
            parts = line.split()
            try:
                locus = parts[0]
                fis = float(parts[1])
                fst = float(parts[2])
                fit = float(parts[3])

                records.append({
                    "Locus": locus,
                    "Fis_genepop": fis,
                    "Fst_genepop": fst,
                    "Fit_genepop": fit,
                })
            except (ValueError, IndexError):
                continue
        fst_locus_df = pd.DataFrame(records)
        fst_global_df = (
            pd.DataFrame([global_row])
            if global_row is not None
            else pd.DataFrame(columns=["Fis_genepop", "Fst_genepop", "Fit_genepop"])
        )
        return {
            "per_locus": fst_locus_df,
            "global": fst_global_df
        }
    def parse_hwe(self, lines: List[str]) -> Dict[str, Any]:
        locus_re = re.compile(r'^Locus\s+"?([^"]+)"?$')
        prob_re  = re.compile(r'^Prob\s*:\s*([0-9.eE+-]+)')
        records = []
        fisher_records = []
        current_locus = None
        in_table = False
        for raw in lines:
            line = raw.strip()
            if not line:
                #an empty usually line ends the table 
                in_table = False
                continue
            m_locus = locus_re.match(line)
            if m_locus:
                current_locus = m_locus.group(1)
                in_table = False
                continue
            if line.startswith("POP") and "P-val" in line:
                in_table = True
                continue
            #skip separators
            if set(line) == {"-"}:
                continue
            #per-population table rows
            if in_table and current_locus is not None:
                parts = line.split()
                if len(parts) >= 2:
                    pop = parts[0]
                    try:
                        pval = float(parts[1])
                    except ValueError:
                        continue
                    records.append({
                        "Population": pop,
                        "Locus": current_locus,
                        "HW_pvalue": pval
                    })
                continue
            #Fisher global per locus
            m_prob = prob_re.match(line)
            if m_prob and current_locus is not None:
                try:
                    fisher_p = float(m_prob.group(1))
                    fisher_records.append({
                        "Locus": current_locus,
                        "HW_fisher_p": fisher_p
                    })
                except ValueError:
                    pass
                continue
        hw_df = pd.DataFrame(records)
        hw_global_df = pd.DataFrame(fisher_records)
        return {
            "per_pop_locus": hw_df,
            "global": hw_global_df
        }
    def parse_genepop_output(self, path: str) -> Dict[str, Any]:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
            file_type = self.detect_genepop_file_type(lines)
        if file_type == "FSTAT":
            return {
                "type": "FSTAT",
                "results": self.parse_fst(lines)
            }
        if file_type == "HWE":
            return {
                "type": "HWE",
                "results": self.parse_hwe(lines)
            }
        raise ValueError("Unrecognized Genepop output file format")

    def on_import_genepop_results(self, event):
        dialog = wx.FileDialog(
            self,
            "Select Genepop output file(s)",
            wildcard="Genepop output (*.FST;*.P;*.txt)|*.FST;*.P;*.txt",
            style=wx.FD_OPEN | wx.FD_MULTIPLE
    )
        if dialog.ShowModal() != wx.ID_OK:
            dialog.Destroy()
            return
        paths = dialog.GetPaths()
        dialog.Destroy()
        for path in paths:
            try:
                parsed = self.parse_genepop_output(path)
                self._handle_parsed_genepop_results(path, parsed)
            except Exception as e:
                wx.MessageBox(
                    f"Failed to parse file:\n{path}\n\n{e}",
                    "Parsing error",
                    wx.ICON_ERROR
                )
    def _handle_parsed_genepop_results(self, path, parsed):
        file_type = parsed["type"]
        results = parsed["results"]
        if file_type == "FSTAT":
            fst_df = results["per_locus"]
            fst_global = results["global"]
            self.genepop_Fst_df = fst_df
            self.genepop_global_Fst_df = fst_global
            self.show_table(fst_df, "Genepop F-statictis (per locus)")
            self.show_table(fst_global, "Genepop F-statictis (global)")
        elif file_type == "HWE":
            hw_df = results["per_pop_locus"]
            hw_global = results["global"]
            self.genepop_hw_df = hw_df
            self.genepop_hw_global = hw_global
            self.show_table(hw_df, "Genepop HWE (per population x locus)")
            self.show_table(hw_global, "Genepop HWE (Fisher's method per locus)")

class App(wx.App):
    def OnInit(self):
        frame = MainFrame(None, f"Version {APP_VERSION}")
        return True

if __name__ == "__main__":
    app = App(False)
    app.MainLoop()

