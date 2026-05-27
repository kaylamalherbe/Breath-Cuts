import * as vscode from 'vscode';
import { FrequencyData, FrequencyAnalyzer } from './frequencyAnalyzer';
import { Logger } from './logger';

export class CursorController {
    private frequencyAnalyzer: FrequencyAnalyzer;
    private smoothedMagnitudes: number[] = [];
    private editorDoc: vscode.TextDocument | undefined; // make sure default file is opened first

    constructor() {
        this.frequencyAnalyzer = new FrequencyAnalyzer();
        this.editorDoc = this.getCurrentEditor()?.document;
        
        // Split the textfile in the bottom editor
        vscode.commands.executeCommand('workbench.action.splitEditorRight');
        
        // Close the first inline-visualiser.txt file in top editor
        const tabs = vscode.window.tabGroups.all.flatMap(group => group.tabs);

        if (this.editorDoc != undefined){
            const tabToClose = tabs.find(tab => 
                tab.input instanceof vscode.TabInputText && 
                tab.input.uri.toString() === this.editorDoc!.uri.toString()
            );
            if (tabToClose) {
                // Close the specific tab
                vscode.window.tabGroups.close(tabToClose);
            }
        }
    }

    private getCurrentEditor(): vscode.TextEditor | undefined {
        return vscode.window.activeTextEditor;
    }

    updateCursors(frequencyData: FrequencyData): void {
        if (!this.editorDoc) {
            Logger.debug('Unable to open visualisation file');
            return;
        }
        let document = this.editorDoc;

        const config = vscode.workspace.getConfiguration('audioVisualizer');
        const smoothing = config.get<number>('smoothing', 0.3);
        
        const globalSensitivity = config.get<number>('sensitivity', 5.0);

        const maxLen = config.get<number>('inlineEditLen', 80);

        // Calculate optimal cursor count based on visible lines
        const optimalCursorCount = this.calculateOptimalCursorCount();
        
        // Get frequency bins
        const bins = this.frequencyAnalyzer.getFrequencyBins(frequencyData, optimalCursorCount);
        
        // Apply exponential smoothing to magnitudes
        const smoothedBins = this.applySmoothingToBins(bins, smoothing);
        
        Logger.debug(`Updating selections: ${smoothedBins.length} bins (auto-configured for ${this.getVisibleLineCount()} visible lines), smoothing: ${smoothing.toFixed(2)}, total energy: ${frequencyData.totalEnergy}`);

        const totalLines = document.lineCount;

        const edit = new vscode.WorkspaceEdit();
        for (let i = 0; i < smoothedBins.length; i++) {
            const magnitude = smoothedBins[i] * globalSensitivity;

            // Lower threshold for test mode visibility
            if (magnitude < 0.001) {
                continue;
            }

            // Place selection on line i (sequential, line-by-line)
            const lineIndex = Math.min(i, totalLines - 1);
            const line = document.lineAt(lineIndex);

            const range = new vscode.Range(line.range.start, line.range.end);

            const myMag = Math.min(magnitude * 0.01, 1.0);
            const newCharLen = Math.round(maxLen*myMag);
            const repeatChar = '|';
            const replaceStr = repeatChar.repeat(newCharLen);

            // Replace with new str, keeping the empty line
            edit.replace(document.uri, range, replaceStr); 
        }

        vscode.workspace.applyEdit(edit);
    }

    clearCursors(): void {
        const editor = this.getCurrentEditor();
        if (!editor) {
            return;
        }
        
        // Reset to single cursor at the beginning
        const position = new vscode.Position(0, 0);
        editor.selection = new vscode.Selection(position, position);

        // LK close the visualiser editor
        const tabs = vscode.window.tabGroups.all.flatMap(group => group.tabs);

        if (this.editorDoc != undefined){
            const tabToClose = tabs.find(tab => 
                tab.input instanceof vscode.TabInputText && 
                tab.input.uri.toString() === this.editorDoc!.uri.toString()
            );
            if (tabToClose) {
                // Close the specific tab
                vscode.window.tabGroups.close(tabToClose);
            }
        }
    }

    private getVisibleLineCount(): number {
        const editor = this.getCurrentEditor();
        if (!editor) {
            return 20; // Fallback if no active editor
        }
        
        // Get the visible range of the editor
        const visibleRanges = editor.visibleRanges;
        
        if (visibleRanges.length === 0) {
            return 20; // Fallback if no visible range available
        }
        
        // Calculate total visible lines across all visible ranges
        let totalVisibleLines = 0;
        for (const range of visibleRanges) {
            totalVisibleLines += range.end.line - range.start.line + 1;
        }
        
        return Math.max(1, totalVisibleLines);
    }

    private calculateOptimalCursorCount(): number {
        const config = vscode.workspace.getConfiguration('audioVisualizer');
        
        // Check if user wants manual control (new setting)
        // const useAutoConfiguration = config.get<boolean>('autoConfigureCursorCount', true);
        const useAutoConfiguration = true;
        
        if (!useAutoConfiguration) {
            // Use manual configuration
            // return config.get<number>('cursorCount', 64);
            return 64;
        }
        
        // Auto-configuration based on visible lines
        const visibleLines = this.getVisibleLineCount();
        const optimalCount = Math.max(8, visibleLines - 2); // At least 8 cursors, but 2 less than visible lines
        
        // Cap at reasonable maximum to avoid performance issues
        // const maxCursors = config.get<number>('maxCursors', 128);
        const maxCursors = 128;
        const finalCount = Math.min(optimalCount, maxCursors);
        
        Logger.debug(`Auto-configured cursor count: ${finalCount} (${visibleLines} visible lines)`);
        return finalCount;
    }

    private applySmoothingToBins(bins: number[], smoothingFactor: number): number[] {
        // Initialize smoothed magnitudes array if empty or size changed
        if (this.smoothedMagnitudes.length !== bins.length) {
            this.smoothedMagnitudes = [...bins]; // Initialize with current values
            return bins; // First frame, no smoothing needed
        }

        // Apply exponential smoothing: smoothed = smoothingFactor * previous + (1 - smoothingFactor) * current
        const smoothedBins: number[] = [];
        for (let i = 0; i < bins.length; i++) {
            const smoothed = smoothingFactor * this.smoothedMagnitudes[i] + (1 - smoothingFactor) * bins[i];
            smoothedBins.push(smoothed);
            this.smoothedMagnitudes[i] = smoothed; // Store for next frame
        }

        return smoothedBins;
    }
}