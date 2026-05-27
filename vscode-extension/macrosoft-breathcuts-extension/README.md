# Macrosoft Breath Shortcuts Extension

### How to use in VSCode:

1. Open VS code from macrosoft-breathcuts-extension folder - it will not work if you open full directory/ repo.
2. Before we can run code, work need to have out folder otherwise next stage won't work - run `npm run compile` in macrosoft-breathcuts-extension folder once you have everything installed:

You need to install npm and typescript before you can use.  
Follow intsruction son this link to how to install npm  
https://docs.npmjs.com/downloading-and-installing-node-js-and-npm  
(NOTE: You might need to install chocolatey before being able to install this)

And then run the following commands to download typescript  
`npm install -g typescript`

Install node modules within this folder  
`npm install @picovoice/picovoice-node`
`npm install fft.js`

Then run compile  
To compile files run  
`npm run compile`

For ML model:  
`pip install sounddevice`  
`pip install torch torchvision torchaudio`  
`pip install librosa`  
`pip install matplotlib`

3. Activate extension in developement window by hitting f5 with **src/extension.ts** file open (located in src folder)
4. Click on the bottom left settings icon and under settings -> extension settings -> "BreathCuts Audio Visualiser Settings" ensure that "Edit Text File Method" is selected with preferred text length under "Inline Text Len"
5. ctrl + shift + P or '>' in the search bar at the top and click on "Start Audio Visualizer (Microphone)" option
6. Drag the opened text file down to the bottom editor window position
7. Speak into the microphone and see your audio input in the text file
8. Try typing into a seperate file while this is running
9. When finished, ctrl + shift + P and click on "Audio Visualizer - Stop Audio Visualizer"
