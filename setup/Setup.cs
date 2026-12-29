// The setup program: Not Skynet installed with a double click, for who has never opened a terminal.
//
// It holds no copy of the product. It runs the same one line the README gives (get.ps1 from the tested `stable`
// branch, which fetches the code and runs install.ps1) with no terminal window, shows the step it is at in a window
// of its own, and keeps everything that was written in %TEMP%\NotSkynetSetup.log. So there is one way of installing,
// and a setup file never goes stale.
//
// Built with the C# compiler every Windows has (no tool to fetch): setup\build.cmd. CI builds it for every release
// (.github/workflows/test.yml: "setup") and hangs it on the release as NotSkynetSetup.exe.
//
//   NotSkynetSetup.exe           the window
//   NotSkynetSetup.exe /quiet    no window: installs, and ends with the installer's exit code
//
// NOTSKYNET_SETUP_SCRIPT: a script file to run in place of the one line (a copy of your own, or a stand-in in a test).
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Text;
using System.Windows.Forms;

static class Setup
{
    const string Url = "https://raw.githubusercontent.com/dashzinho/not-skynet/stable/get.ps1";
    static readonly string LogFile = Path.Combine(Path.GetTempPath(), "NotSkynetSetup.log");
    static readonly object Gate = new object();

    // The installer's own lines, said the way a person who is not technical reads them: the first match wins.
    static readonly string[][] Steps = {
        new[] { "Installing git", "Getting a tool he needs (Windows may ask you to allow it)" },
        new[] { "fetching git", "Getting a tool he needs" },
        new[] { "Fetching Not Skynet", "Downloading Not Skynet" },
        new[] { "bringing it up to date", "Bringing Not Skynet up to date" },
        new[] { "1. ", "Looking at this PC" },
        new[] { "2. ", "Looking at this PC" },
        new[] { "3. ", "Looking at this PC" },
        new[] { "4. ", "Installing what is missing (this is the long part)" },
        new[] { "5. ", "Getting his hearing and his voice" },
        new[] { "6. ", "Putting the last pieces in place" },
        new[] { "The health check", "Checking that everything works" },
        new[] { "Done in", "Done" },
    };

    public static string Plain(string line)
    {
        string t = (line ?? "").Trim();
        foreach (string[] s in Steps) if (t.StartsWith(s[0], StringComparison.OrdinalIgnoreCase) || (s[0].Length > 3 && t.IndexOf(s[0], StringComparison.OrdinalIgnoreCase) >= 0)) return s[1];
        return null;
    }

    // "[ 42%] his speech model: 620 of about 2010 MB": how far the long part is (install.ps1: Progress). -1: another line.
    public static int Percent(string line, out string what)
    {
        what = "";
        System.Text.RegularExpressions.Match m = System.Text.RegularExpressions.Regex.Match(line ?? "", @"^\s*\[\s*(\d{1,3})%\]\s*(.*)$");
        if (!m.Success) return -1;
        what = m.Groups[2].Value.Trim();
        return Math.Min(100, int.Parse(m.Groups[1].Value));
    }

    static void Log(string line)
    {
        lock (Gate) { try { File.AppendAllText(LogFile, line + Environment.NewLine, Encoding.UTF8); } catch { } }
    }

    // The installer, with no window of its own. `harness`: what he thinks with when this PC has nothing for that yet
    // ("" leaves it to the installer). Each line it writes goes to `onLine`; the exit code comes back.
    public static Process Start(string harness, bool? voice, bool brainOnly, Action<string> onLine, Action<int> onEnd)
    {
        try { File.WriteAllText(LogFile, "Not Skynet setup, " + DateTime.Now.ToString("u") + Environment.NewLine, Encoding.UTF8); } catch { }
        string own = Environment.GetEnvironmentVariable("NOTSKYNET_SETUP_SCRIPT");
        string args = !string.IsNullOrEmpty(own)
            ? "-NoProfile -ExecutionPolicy Bypass -File \"" + own + "\""
            : "-NoProfile -ExecutionPolicy Bypass -Command \"[Net.ServicePointManager]::SecurityProtocol = 'Tls12'; $global:LASTEXITCODE = 0; irm " + Url + " | iex; exit $LASTEXITCODE\"";
        ProcessStartInfo si = new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe"), args);
        si.UseShellExecute = false; si.CreateNoWindow = true;
        si.RedirectStandardOutput = true; si.RedirectStandardError = true; si.RedirectStandardInput = true;
        si.StandardOutputEncoding = Encoding.UTF8; si.StandardErrorEncoding = Encoding.UTF8;
        si.EnvironmentVariables["NOTSKYNET_SETUP"] = "1";                    // install.ps1: a person is there, though no terminal is
        if (!string.IsNullOrEmpty(harness)) si.EnvironmentVariables["NOTSKYNET_INSTALL_HARNESS"] = harness;
        if (voice.HasValue) si.EnvironmentVariables["NOTSKYNET_INSTALL_VOICE"] = voice.Value ? "1" : "0";
        if (brainOnly) si.EnvironmentVariables["NOTSKYNET_INSTALL_PARTS"] = "brain";
        Process p = new Process(); p.StartInfo = si; p.EnableRaisingEvents = true;
        DataReceivedEventHandler take = delegate(object s, DataReceivedEventArgs e) { if (e.Data == null) return; Log(e.Data); if (onLine != null) onLine(e.Data); };
        p.OutputDataReceived += take; p.ErrorDataReceived += take;
        p.Exited += delegate { p.WaitForExit(); int code = p.ExitCode; Log("exit code " + code); if (onEnd != null) onEnd(code); };
        p.Start();
        p.StandardInput.Close();                                             // nothing is asked in a terminal nobody sees
        p.BeginOutputReadLine(); p.BeginErrorReadLine();
        return p;
    }

    [STAThread]
    static int Main(string[] argv)
    {
        foreach (string a in argv) if (a.Equals("/quiet", StringComparison.OrdinalIgnoreCase) || a.Equals("-quiet", StringComparison.OrdinalIgnoreCase)) {
            Process q = Start(Environment.GetEnvironmentVariable("NOTSKYNET_INSTALL_HARNESS") ?? "", null, false, null, null);
            q.WaitForExit();
            return q.ExitCode;
        }
        Application.EnableVisualStyles();
        Application.Run(new Window());
        return 0;
    }

    class Window : Form
    {
        Label head, step, note; ProgressBar bar; TextBox details; Button go, more, close; ComboBox mind; Label mindLabel; CheckBox natural, only;
        Process running; bool done; string lastPlain = "";
        static readonly string[][] Minds = {
            new[] { "", "Use what this PC already has (else Claude)" },
            new[] { "claude-code", "Claude (needs Claude Pro or Max)" },
            new[] { "codex", "Codex (needs a ChatGPT plan)" },
            new[] { "opencode", "OpenCode (free models, or your own keys)" },
        };

        public Window()
        {
            Text = "Not Skynet Setup"; ClientSize = new Size(560, 290); FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen; Font = new Font("Segoe UI", 9.5f); BackColor = Color.White;
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
            head = new Label { Text = "Install Not Skynet", Font = new Font("Segoe UI Semibold", 16f), Location = new Point(24, 18), AutoSize = true };
            note = new Label { Location = new Point(26, 58), Size = new Size(510, 90),
                Text = "An assistant that runs this PC by voice. Setup downloads what he needs (3 GB, or 6 GB with an NVIDIA card) and takes " +
                       "10 to 20 minutes, mostly waiting. Then he introduces himself and asks what you want to call him.\n" +
                       "He thinks with a service of yours. A free Claude account does not work; OpenCode has free models." };
            mindLabel = new Label { Text = "He thinks with:", Location = new Point(26, 156), AutoSize = true };
            mind = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Location = new Point(130, 152), Width = 330 };
            foreach (string[] m in Minds) mind.Items.Add(m[1]);
            mind.SelectedIndex = 0;
            // (only where it can run: NVIDIA's own tool is there; install.ps1 looks at the card, the memory and the disk)
            natural = new CheckBox { Text = "Also add his natural voice later, in the background (11 GB more)", Location = new Point(29, 188), AutoSize = true, Checked = true,
                Visible = File.Exists(Path.Combine(Environment.SystemDirectory, "nvidia-smi.exe")) };
            only = new CheckBox { Text = "Only the brain, a memory for the AIs you use, without him (about 100 MB)", Location = new Point(29, 212), AutoSize = true };
            only.CheckedChanged += delegate { mind.Enabled = natural.Enabled = !only.Checked; };
            step = new Label { Location = new Point(26, 152), Size = new Size(510, 22), Visible = false, Font = new Font("Segoe UI Semibold", 10f) };
            bar = new ProgressBar { Location = new Point(26, 182), Size = new Size(508, 14), Style = ProgressBarStyle.Marquee, MarqueeAnimationSpeed = 30, Visible = false };
            details = new TextBox { Location = new Point(26, 290), Size = new Size(508, 190), Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Font = new Font("Consolas", 8.5f), BackColor = Color.White, Visible = false };
            more = new Button { Text = "Show details", Location = new Point(26, 244), Size = new Size(110, 30), Visible = false, FlatStyle = FlatStyle.System };
            go = new Button { Text = "Install", Location = new Point(334, 244), Size = new Size(96, 30), FlatStyle = FlatStyle.System };
            close = new Button { Text = "Cancel", Location = new Point(438, 244), Size = new Size(96, 30), FlatStyle = FlatStyle.System };
            Controls.AddRange(new Control[] { head, note, mindLabel, mind, natural, only, step, bar, details, more, go, close });
            AcceptButton = go;
            go.Click += delegate { Begin(); };
            close.Click += delegate { Close(); };
            more.Click += delegate {
                bool open = !details.Visible; details.Visible = open; more.Text = open ? "Hide details" : "Show details";
                ClientSize = new Size(560, open ? 496 : 290);
            };
            FormClosing += delegate(object s, FormClosingEventArgs e) {
                if (running == null || done) return;
                if (MessageBox.Show(this, "Setup is still working. Stop it?", Text, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) { e.Cancel = true; return; }
                try { Process.Start(new ProcessStartInfo("taskkill", "/PID " + running.Id + " /T /F") { CreateNoWindow = true, UseShellExecute = false }); } catch { }
            };
        }

        void Begin()
        {
            AcceptButton = null; go.Enabled = false; go.Visible = false; mind.Visible = false; mindLabel.Visible = false;
            bool? voice = natural.Visible ? (bool?)natural.Checked : null; natural.Visible = only.Visible = false;
            step.Visible = true; bar.Visible = true; more.Visible = true; step.Text = "Starting ..."; ActiveControl = close;
            note.Text = "You can keep using the PC. Windows may ask once or twice whether a program may be installed: say yes.";
            running = Start(Minds[mind.SelectedIndex][0], voice, only.Checked, delegate(string line) { try { BeginInvoke((Action)delegate { Line(line); }); } catch { } },
                                                          delegate(int code) { try { BeginInvoke((Action)delegate { End(code); }); } catch { } });
        }

        void Line(string line)
        {
            details.AppendText(line + Environment.NewLine);
            string what; int far = Percent(line, out what);
            if (far >= 0) {
                if (bar.Style != ProgressBarStyle.Continuous) bar.Style = ProgressBarStyle.Continuous;
                bar.Value = Math.Max(bar.Value, far); step.Text = far + "%  Getting " + what; lastPlain = "Getting " + what; return;
            }
            string p = Plain(line);
            if (p != null && p != "Done") { lastPlain = p; step.Text = p + " ..."; }
            if (line.TrimStart().StartsWith("One thing is yours", StringComparison.OrdinalIgnoreCase)) {
                mine = line.Trim(); step.Text = "Waiting for you to sign in ...";
                note.Text = "One thing is yours: a window has opened to sign in to what he thinks with. He starts once that is done.";
            }
            if (line.StartsWith("Signed in to", StringComparison.OrdinalIgnoreCase)) mine = "";
        }
        string mine = "";

        void End(int code)
        {
            done = true; bar.Style = ProgressBarStyle.Continuous; bar.Value = code == 0 ? 100 : 0; close.Text = "Close"; AcceptButton = close;
            if (code == 0 && only.Checked) {
                head.Text = "Your brain is ready"; step.Text = "Connect the AI you use to it."; mine = "";
                note.Text = "The details below end with the line that does it: paste it in PowerShell.";
                if (!details.Visible) more.PerformClick();
            } else if (code == 0) {
                head.Text = "Not Skynet is installed"; step.Text = "He is starting now.";
                note.Text = (mine.Length > 0 ? "You have not signed in to what he thinks with yet: the details below say how. He waits for it.\n" : "") +
                            "In about a minute he introduces himself: just answer him out loud. If he does not hear his name, press Ctrl+Alt+J and talk.";
            } else {
                head.Text = "Setup could not finish"; step.Text = lastPlain.Length > 0 ? "It stopped at: " + lastPlain : "It stopped before it began.";
                note.Text = "Nothing is broken: run this setup again and it carries on where it stopped. The details below say what went wrong; they are also kept in " + LogFile + ".";
                if (!details.Visible) more.PerformClick();
            }
        }
    }
}
