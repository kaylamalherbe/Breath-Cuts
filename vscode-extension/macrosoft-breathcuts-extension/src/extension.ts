import * as vscode from 'vscode';
import * as path from 'path';
import * as fs from 'fs';
import { AudioVisualizer } from './audioVisualizer';
import { Logger } from './logger';
import { spawn, ChildProcess } from 'child_process';
import { getWebviewContent, getScreenContent } from './webview/webview';

let audioVisualizer: AudioVisualizer | undefined;
let breathProcess: ChildProcess | undefined;
let statusBarItem: vscode.StatusBarItem;
let webviewPanel: vscode.WebviewPanel | undefined;
let currentOnboardingStep: number = 1;
let commandMapOpenTime: number | undefined;

async function openDefaultVisualizationFile(context: vscode.ExtensionContext): Promise<void> {

    try {
        // Get the default visualization file from the extension's assets
        let defaultFilePath = path.join(context.extensionPath, 'assets', 'inline-visualiser.txt');
        
        // Check if the file exists
        if (!fs.existsSync(defaultFilePath)) {
            Logger.debug('Default visualization file not found at: ' + defaultFilePath);
            return;
        }

        // Open the file
        const document = await vscode.workspace.openTextDocument(defaultFilePath);
        await vscode.window.showTextDocument(document);
        
        Logger.debug('Opened default visualization file for enhanced visual experience');
    } catch (error) {
        Logger.error(`Failed to open default visualization file: ${error}`);
    }
}


let stdoutBuffer = ''; 

function startBreathSubprocess(context: vscode.ExtensionContext) {
    const scriptPath = path.join(context.extensionPath, 'src/classifier.py');
    
    // on Mac (darwin) the python command is python3 
    // this ensures subprocess starts across different operating systems
    const pythonCommand = process.platform === 'darwin' ? 'python3' : 'python';
    breathProcess = spawn(pythonCommand, [scriptPath]);
    
    breathProcess.stdout?.on('data', (chunk: Buffer) => {
        stdoutBuffer += chunk.toString();
        
        let boundary = stdoutBuffer.indexOf('\n');
        while (boundary !== -1) {
            const line = stdoutBuffer.slice(0, boundary).trim();
            stdoutBuffer = stdoutBuffer.slice(boundary + 1);
            
            if (line) {
                try {
                    const result = JSON.parse(line);
                    Logger.debug(`Received classification result: ${line}`);
                    handleClassification(result);
                } catch (e) {
                    Logger.error(`JSON Parse Error: ${e}`);
                }
            }
            boundary = stdoutBuffer.indexOf('\n');
        }
    });

    breathProcess.stderr?.on('data', (data) => {
        Logger.error(`Python Error: ${data}`);
    });
}

function handleClassification(result: any) {
    Logger.info(`$(mic) Breath: ${result.label} (${(result.confidence * 100).toFixed(0)}%)`);

    if (statusBarItem) {
        statusBarItem.text = `$(mic) Breath: ${result.label} (${(result.confidence * 100).toFixed(0)}%)`;
        statusBarItem.show();
        

        // send pass/fail to webview during onboarding
        const stepLabelMap: { [key: number]: string } = { // maps to step number for onboarding process
            2: 'short_exhale', 
            3: 'two_short_exhales',
            4: 'long_exhale',
            5: 'long_inhale', 
            6: 'short_inhale'
        };

        // checks whether detected label matches what the current practice screen is expecting
        if (webviewPanel && currentOnboardingStep >= 2 && currentOnboardingStep <= 6) {
            const expectedlabel = stepLabelMap[currentOnboardingStep];
            // if it matches, send breathPass to webview
            if (result.label === 'silence') { return; }
            if (result.label === expectedlabel) {
                webviewPanel.webview.postMessage({
                    type: 'breathPass',
                    confidence: result.confidence
                });
                // if it doesn't match, send breathFail to webview
            } else {
                webviewPanel.webview.postMessage({
                    type: 'breathFail'
                });
            }
        }

        // allow two short exhales to redo onboarding within 10 seconds of command map appearing
        if (result.label === 'two_short_exhales' && currentOnboardingStep === 7 && commandMapOpenTime) {
            const elapsed = Date.now() - commandMapOpenTime;
            if (elapsed < 14000) {
                commandMapOpenTime = undefined;
                webviewPanel?.webview.postMessage({
                    type: 'renderStep',
                    html: getScreenContent(1),
                    step: 1
                });
                currentOnboardingStep = 1;
                return;
            }
        }
        
        // implement shortcut in editor here?
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            Logger.info(`Active editor not found - open a file!`)
        } else {
            // perform short cut based on classification
            performShortcut(result.label);
        }


            
    } else {
        Logger.warn('Status bar item not in4itialized to display breath classification results');
    }
}

function performShortcut(label: string) {
    // Map labels to VSCode commands - this should be linked to user configuration in the future
    const settingsConfig = vscode.workspace.getConfiguration('breathcuts');

    const commandMap: { [key: string]: string } = {
        "short_exhale":             settingsConfig.get<string>('shortExhale', "workbench.action.files.save"),
        "two_short_exhales":         settingsConfig.get<string>('twoShortExhales', "editor.action.commentLine"), 
        "long_exhale":              settingsConfig.get<string>('longExhale', "cursorPageDown"),
        "long_inhale":              settingsConfig.get<string>('longInhale', "cursorPageUp"),
        "short_inhale":             settingsConfig.get<string>('shortInhale', "editor.toggleFold"), 
    };

    const command = commandMap[label];
    if (command) {
        try {
            vscode.commands.executeCommand(command);
            // Logger.info(command)
            vscode.window.showInformationMessage(command);
            Logger.info(`$(Performed short cut): ${command} )`);
        } catch (error) {
            // this doesn't actually show, if command is invalid it just doesn't do anything
            vscode.window.showWarningMessage('Invalid command inputted');
        }
    }
}

export function activate(context: vscode.ExtensionContext) {
    // Initialize logging
    Logger.initialize();
    Logger.info('Multiline Cursor Breathcuts activated');

    // Register commands
    // define status bar at the bottom right of the vscode window
    statusBarItem = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
    context.subscriptions.push(statusBarItem);

    const stopCommand = vscode.commands.registerCommand('breathcuts.stop', () => {
        if (audioVisualizer || breathProcess) {
            audioVisualizer?.stop();
            audioVisualizer = undefined;

            if (breathProcess) {
                breathProcess.kill();
                breathProcess = undefined;
            }

            statusBarItem.hide();
            vscode.window.showInformationMessage('Breathcuts stopped');
        } else {
            vscode.window.showWarningMessage('Breathcuts is not running');
        }
    });

    const configureCommand = vscode.commands.registerCommand('breathcuts.configure', () => {
        vscode.commands.executeCommand('workbench.action.openSettings', 'breathcuts');
    });


    const startMicrophoneCommand = vscode.commands.registerCommand('breathcuts.startMicrophone', async () => {
        // Implement when we want to open visualiser and webview at the same time. 
        const panel = vscode.window.createWebviewPanel(
            'breathControl',
            'Breath Control',
            vscode.ViewColumn.One,
            { 
                enableScripts: true,
                retainContextWhenHidden: true // keeps webview state when panel is moved or hidden
            }
        );
        webviewPanel = panel;

        panel.webview.html = getWebviewContent();

        // handle navigation messages from the webview
        panel.webview.onDidReceiveMessage(
        message => {
            if (message.type === 'ready') {
                currentOnboardingStep = 1;
                panel.webview.postMessage({
                    type: 'renderStep',
                    html: getScreenContent(1),
                    step: 1,
                });
            }
            if (message.type === 'goToStep') {
                currentOnboardingStep = message.step;
                // record when command map opens to enable redo window
                if (message.step === 7) {
                    // delay matches when the redo bar starts appearing on screen
                    setTimeout(() => {
                        commandMapOpenTime = Date.now();
                    }, 11000);
                }
                panel.webview.postMessage({
                    type: 'renderStep',
                    html: getScreenContent(message.step),
                    step: message.step,
                });
            }
            if (message.type === 'finished') {
                currentOnboardingStep = 0;
                panel.dispose();
            }
        },
        undefined,
        context.subscriptions
        );
        
        if (audioVisualizer) {
            vscode.window.showWarningMessage('Breathcuts is already running');
            return;
        }

        try {
            // Open default visualization file first
            await openDefaultVisualizationFile(context);
            
            Logger.info('Starting Breathcuts with microphone');

            startBreathSubprocess(context);
            audioVisualizer = new AudioVisualizer(undefined, true, breathProcess);
            await audioVisualizer.startMicrophoneMode();
            vscode.window.showInformationMessage('Breathcuts started with microphone');
        } catch (error) {
            Logger.error(`Error starting microphone mode: ${error}`);
            vscode.window.showErrorMessage(`Failed to start microphone mode: ${error}`);
        }
    });

    // WEBVIEW CODE ADDED HERE
    console.log('Breath Control is active');

    // const showWebview = vscode.commands.registerCommand('breath-control.start', () => {
    //   const panel = vscode.window.createWebviewPanel(
    //     'breathControl',
    //     'Breath Control',
    //     vscode.ViewColumn.One,
    //     { enableScripts: true }
    //   );

    //   panel.webview.html = getWebviewContent();
    // })

    // Clean up on deactivation
    context.subscriptions.push(stopCommand, configureCommand, startMicrophoneCommand);
}

export function deactivate() {
    if (audioVisualizer) {
        audioVisualizer.stop();
        audioVisualizer = undefined;
    }

    if (breathProcess) {
        breathProcess.kill();
        breathProcess = undefined;
    }
}