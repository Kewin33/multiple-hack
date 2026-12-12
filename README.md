# Marble Cognition

**An AI assistant that watches how you work, learns the tasks you repeat, and offers to do the next one at the right moment.**

Copying requests from an inbox into a CRM is the same few steps, over and over. Do it a few times and Marble understands the task: what you read, where you type it, and what "done" looks like. When the next request comes in, it offers to do it for you. You check the values, approve, and watch it work.

There is no macro to record and no prompt to write.

## How it works

| | What happens | Who does it |
|---|---|---|
| **1. Watch** | Marble records clicks, typing and screenshots on the demo desktop | Recorder |
| **2. Understand** | It works out which actions belong together, spots the repeated task and turns it into steps | **AI model** |
| **3. Ask** | If your reason for a choice isn't clear, it asks you | **AI model** |
| **4. Suggest** | It reads the next record on screen and prepares the values | **AI model** |
| **5. Wait** | It holds the suggestion until you reach a natural pause | Fixed rules |
| **6. Act** | After you approve, it clicks and types in the real apps, then checks the result | Fixed steps, no AI |

The AI does the learning and judging. It can only suggest: it has no way to click or type. Once you approve a plan, Marble follows exactly those steps.

## When it helps, and when it stays quiet

This was the question behind the challenge. Marble holds a suggestion back while:

- you have clicked, typed or scrolled in the last 1.5 seconds
- you are in the middle of filling in a form
- another suggestion or run is already active
- it isn't sure whether the last input came from you

It suggests nothing at all until it has seen you complete the task at least twice. If you reject a suggestion, it won't offer that record again.

## What you need

- **A supported computer** with about 5 GB of free disk space

  | Computer | Supported |
  |---|---|
  | Windows 10 or 11 (Intel/AMD) | Yes, not yet tested by us |
  | Mac with Apple Silicon, macOS 14 or newer | Yes, not yet tested by us |
  | Linux (Intel/AMD) | Yes, this is what we tested on |
  | Intel Mac, or Windows on ARM | No |

- **An OpenAI API key** with access to `gpt-6.2-astra`, or a **Gemini API key**. Marble cannot learn anything without one.

Marble works in its own Linux desktop, which opens in a browser tab. With the setup below, it cannot see or control your own screen or apps.

## Set it up

### 1. Install four tools

- [Docker Desktop](https://www.docker.com/products/docker-desktop/). Start it and leave it running.
- [uv](https://docs.astral.sh/uv/getting-started/installation/), which runs Marble
- [Node.js](https://nodejs.org/) 22.12 or newer
- Cua, which shows the demo desktop in your browser. On Windows, use the [installer](https://cua.ai/download). On Mac and Linux, run:

  ```sh
  curl -fsSL https://cua.ai/install.sh | sh -s -- --only spaces --no-onboarding
  ```

### 2. Download Marble and the demo desktop

```sh
git clone https://github.com/Kewin33/multiple-hack.git
cd multiple-hack
docker pull ghcr.io/trycua/linux@sha256:a54f40c5d5153d7d93b401081282d0aadc143bfb4352ea4efe65a3b135a0ae01
```

### 3. Add your API key

```sh
cp .env.example .env
```

Open `.env` in a text editor and set these two lines. Add them if they are missing.

```ini
OPENAI_API_KEY=your-key
COPILOT_DESKTOP=docker
```

To use Gemini instead:

```ini
GEMINI_API_KEY=your-key
COPILOT_MODEL_PROVIDER=gemini
COPILOT_DESKTOP=docker
```

`COPILOT_DESKTOP=docker` keeps Marble inside the demo desktop. Don't leave it out on Linux, or Marble will record your real screen.

### 4. Build the dashboard

```sh
cd web
npm ci
npm run build
cd ..
```

### 5. Start Marble

```sh
uv run --python 3.13 python -m copilot
```

Two browser tabs open: the **demo desktop** and the **Marble dashboard**. Put them side by side. If one doesn't open, use the links printed in the terminal.

Press Enter in the terminal to stop.

## Try it

Work in the demo desktop and keep an eye on the dashboard. The demo apps are in German, and Marble's questions and explanations may be too. All the data is made up.

### 1. Teach Marble a task

The inbox (*Anfrageeingang*) is on the left and the CRM is on the right.

1. Click request **A-101** in the inbox.
2. Type its details into the CRM:

   | CRM field | What to enter |
   |---|---|
   | *Name* | The sender |
   | *Firma* | The company |
   | *Anliegen* | The subject line |

3. Click **Entwurf speichern** (save draft).
4. Do the same for **A-102** and **A-103**.

Letters such as *ö* and *ü* may not come through the browser tab. Just carry on without them.

**You should see:** the task appears on the dashboard under **Recognized workflows**. If Marble asks a question, answer it there.

### 2. Let Marble do the next one

1. Click **A-104** in the inbox, then leave the mouse and keyboard alone.
2. A suggestion appears on the dashboard with the values it read. Check them.
3. Click **Approve this run** and watch the demo desktop. Marble fills in the CRM and saves the draft.

Use **reject** to turn down a single suggestion. **later** silences the whole task until you restart Marble.

### 3. Test its manners

- **Interrupt it.** Open **A-105**, approve the suggestion, then click somewhere in the demo desktop while Marble is working. It stops before its next action and leaves the rest to you.
- **Give it a gap.** Open **A-106**, which has no company. Marble should mark that value as *Missing* and leave the field alone instead of inventing one.

### 4. Give it a task that needs judgement

Click **B · Support Desk** on the dashboard.

1. Sort **T-201** into *Abrechnung* (billing), **T-202** into *Technik* (technical) and **T-203** into *Vertragsänderung* (contract change). Click **Zuordnung speichern** after each one.
2. Sort **T-205**, which fits more than one category. Marble may ask why you chose it. Answer on the dashboard.
3. Open **T-208**, another unclear case, and see whether Marble applies your rule.

### 5. Let it finish your typing

1. Open **A-101** in the inbox again.
2. Type `Nord` into *Firma* in the CRM and wait two seconds.
3. The rest of the company name appears in grey. Press **Tab** twice quickly to accept it, or **Esc** to dismiss it.

### 6. Optional: ask for something directly

Spotlight is a small bar that floats on your own desktop. Keep Marble running and open a second terminal in the `multiple-hack/web` folder. Paste in the dashboard link from the first terminal.

Mac and Linux:

```sh
MARBLE_AUTH_URL="dashboard-link" npm run desktop
```

Windows PowerShell:

```powershell
$env:MARBLE_AUTH_URL="dashboard-link"
npm run desktop
```

Click the Marble dot at the bottom right and type *"Check disk space and show uptime"*. The AI turns your request into steps, and you approve them before they run in the demo desktop. Spotlight handles system information, new folders and web links.

The ring around the dot shows what Marble is doing: green is ready, blue is thinking, purple is working, amber is waiting for your approval, grey is paused and red is a problem.

### 7. See what Marble remembers

Click **Memory** at the top of the dashboard. It shows the text Marble has read from screenshots and stored on your computer, which is what the grey suggestions in step 5 come from.

- **Recent screenshots** lists the last 30 with their window title. **Indexed** means the text is stored; **Waiting** means it will be read when the desktop is quiet. Click a row to see the screenshot.
- **Stored text** lists the saved lines, newest first. Search for a word you just saw on screen to check that it was captured, usually 3 to 6 seconds after your last click or scroll.

## Optional: run natively on Linux

This is how we developed Marble, but **Marble then records your real screen**, keyboard and mouse, and sends screenshots to your AI provider. Close anything private first. For judging, the Docker setup above is the safer choice.

You need an X11 session (not Wayland) and these packages:

```sh
sudo apt install -y xdotool imagemagick x11-utils libxi6 tesseract-ocr tesseract-ocr-eng python3-gi gir1.2-atspi-2.0 gir1.2-gtk-3.0 at-spi2-core
```

Leave `COPILOT_DESKTOP` out of `.env` (or set it to `native`), build the dashboard as in step 4, then start everything with one command:

```sh
scripts/start-native.sh
```

It starts Marble and the Spotlight dot together; the demo apps open on your own screen. Quit from the tray icon or press Ctrl+C. Grey suggestions work in any text field that supports Linux accessibility, such as LibreOffice Writer. In Chrome, start it with `--force-renderer-accessibility` first. Details (in German): [docs/02-techstack.md](docs/02-techstack.md#nativer-betrieb-unter-linux-x11).

## If something goes wrong

| What you see | What to do |
|---|---|
| An error about Docker at startup | Make sure Docker Desktop is running |
| An error about `cua` at startup | Install Cua, open a new terminal and start again |
| `dashboard_not_built` | Repeat step 4, then restart Marble |
| The dashboard says OFFLINE | Open the full dashboard link from the terminal. It changes with every start |
| "API_KEY fehlt" (key missing) | Add the key to `.env` and restart. Keys typed into the dashboard's preferences are not used |
| Another model error | Check that your key is valid and can use the model. You can set a different one with `OPENAI_MODEL` or `GEMINI_MODEL` in `.env` |
| No suggestion appears | Check that the task is listed under **Recognized workflows**. If it isn't, do one more request by hand. If it is, open a request you haven't used yet and wait |
| You want to start over | Stop Marble, delete the `out` folder and start again |

## Good to know

- **This is a hackathon prototype.** Our end-to-end tests used a live AI model with simulated mouse and keyboard input, so timing and wording may differ for you.
- **What we developed and tested on:** Ubuntu 24.04.5 LTS with XFCE (X11) in a KVM virtual machine used over remote desktop, 4 vCPUs (Intel Xeon Skylake), 7.7 GiB RAM, 232 GB disk, 1512 × 950 screen; Python 3.12, uv 0.13, Electron 39.8, Chrome 159, Tesseract 5.3.4, LibreOffice 24.2. This is for reference, not a minimum.
- **Your data:** Marble sends screenshots of the demo desktop, and what you type there, to the AI provider you chose. Don't enter anything private. Recordings stay on your computer in the `out` folder.

---

Built for Marble's computer-use track at the Make It Hackathon, Munich.
