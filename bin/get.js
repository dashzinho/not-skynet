#!/usr/bin/env node
// One command for a PC that has Node.js:   npx github:dashzinho/not-skynet#stable
// It runs get.ps1 (beside this folder), which puts the code in your home folder and runs the installer there: the
// same thing the README's PowerShell line does. Nothing is installed by npm itself, and this file does nothing else.
'use strict';
const path = require('path');
const { spawnSync } = require('child_process');
if (process.platform !== 'win32') { console.error('Not Skynet runs on Windows 10 and 11.'); process.exit(1); }
const r = spawnSync('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(__dirname, '..', 'get.ps1')], { stdio: 'inherit' });
process.exit(typeof r.status === 'number' ? r.status : 1);
