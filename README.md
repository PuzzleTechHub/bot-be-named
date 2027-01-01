# BBN (Bot-Be-Named)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

- [BBN (Bot-Be-Named)](#bbn-bot-be-named)
  - [What is Bot-Be-Named](#what-is-bot-be-named)
  - [How to install](#how-to-install)
  - [Current Modules](#current-modules)
  - [Acknowledgements](#acknowledgements)
  - [Contributing/Issues](#contributingissues)

## What is Bot-Be-Named

A Discord bot that interoperates with Google Sheets to smoothen solving puzzle hunts.

If you would like to add our instance of Bot-Be-Named to your server, please see below.

Bot-Be-Named is currently set up with our own configurations and environment variables, so might have assumptions that don't work for you. Please contact us if you need **a Bot invite link**, or to set up your own fork/instance of the bot.

## Inviting the Bot to your server

- Join the bot's discord server at `discord (dot) gg / x8f2ywHUky`

- There is an instance of the bot currently on that server, named `~Bot Be Named`. Click on that name - Add App - Add it to your discord server. Note that you need "Manage Server" permission to do that.

- Use `~about` to get a quick guide to the bot, and `~info` for all the commands that will come in very handy for you.

- In case of any problems, message us on discord or [open a new issue on Github](https://github.com/PuzzleTechHub/bot-be-named/issues/new)

## How to install your own instance

### Running your own Bot Be Named for contributing

Welcome! Once you've followed these instructions, you should be good to start contributing.

#### Before you start

| You need | Cost |
| --- | --- |
| [Python 3.12](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads) | Free |
| [Pip package installer](https://www.geeksforgeeks.org/python/download-and-install-pip-latest-version/) or equivalent | Free |
| A [Discord account](https://discord.com/register) and a [test server you own](https://support.discord.com/hc/en-us/articles/204849977-How-do-I-create-a-server) | Free |
| A personal [Google account](https://accounts.google.com/signup) | Free for this use |
| A [Postgres database](https://www.postgresql.org/download/) (see [step 4](#4-set-up-a-database)) - we use [Supabase](https://supabase.com/) | Free tier |
| A [GeoNames account](https://www.geonames.org/login) (optional, only for some functions) | Free |

Be sure to not commit `.env` or `client_secret.json`. Both are already in `.gitignore`.

#### 1. Clone the repo and install requirements

Try not to clone the repo in a cloud storage directory.

```bash
# Clone the repo from github
git clone https://github.com/PuzzleTechHub/bot-be-named.git
cd bot-be-named

# Make a virtual environment with Python 3.12
python3.12 -m venv venv
# Start the virtual environment
source venv/bin/activate        # Windows: venv\Scripts\activate

# Install the bot's packages, plus ruff and pytest for working on it
pip install -r requirements-dev.txt

# Install pre-commit, if not installed already
pip install pre-commit
# Install pre-commit hooks, like ruff
pre-commit install

# Make.env file from template
cp .env.template .env           # Windows: copy .env.template .env
```
Debian and Ubuntu spit the venv/pip support into separate packages, so if creating the venv raises an `ensurepip` error, run `sudo apt install python3.12-venv` first.

You'll fill in `.env` in step 5. This file stores all environment variables and is used by the file which is used by [python-dotenv](https://github.com/theskumar/python-dotenv) package. Depending on your setup, you may have another way of loading environment variables.

#### 2. Create the Discord bot

1. Go to the [Discord Developer Portal](https://discord.com/developers/applications), and make a **New Application**.
2. Open the **Bot** tab. Click **Reset Token**, copy the token and save it. You'll need it later. If you forget the token, reset and copy the new one.
3. On the same tab, under **Privileged Gateway Intents**, turn on **Server Members Intent** and **Message Content Intent**, then save. [Intents and permissions](#intents-and-permissions) says why.
4. Open the **Installation** tab. Make sure **Guild Install** is on, add the `bot` scope to the guild install, and give it **Administrator** for your private test server. For a real hunt server, you can give it only the [permissions it needs](#intents-and-permissions) instead.
5. Open the install link, pick your test server and authorise it. Don't worry, the bot will appear offline, until Step 6.
6. In Discord (not the Developer Portal), turn on **Developer Mode** (User Settings -> Advanced), right-click your own name and **Copy User ID**. That's `BOT_OWNER_DISCORD_ID`.

#### 3. Create the Google service account

BBN edits its sheets through a service account: essentially its own email and credentials. Use a personal account while logged in to Google Cloud.

1. In the [Google Cloud console](https://console.cloud.google.com/), create a new project (e.g. `bbn-dev`) and make sure it's selected at the top.
2. Go to **APIs & Services -> Library** and enable both the **Google Sheets API** and the **Google Drive API**.
3. Go to **IAM & Admin -> Service Accounts -> Create service account**. You'll only need to give it a name.
4. Open the new account, go to the **Keys** tab, click **Add key -> Create new key -> JSON**. A file should download.
5. Rename it to `client_secret.json` and put it in the root of your `bot-be-named` folder, next to `bot.py`.
6. Copy the `client_email` from that file (it ends in `iam.gserviceaccount.com`). Your tests sheet must give this email **Editor** permissions, the same way you'd share with a person, or you can set the sheet's general access to "Anyone with the link" as Editor.

#### 4. Set up a database

Pick one. The bot creates its tables on first start, so an empty database is all you need.

**Option A: Supabase** (recommended, what we use in prod)

1. Create a free project at [supabase.com](https://supabase.com/) and save the database password it asks for.
2. Click **Connect** at the top of the project, use "Direct Connection" if your network is configured with IPv6. Otherwise, use "Session Pooler".
3. Scroll down and copy the Connection String. When we paste it into `.env` in the next step, replace `[YOUR-PASSWORD]` with your actual project password. A `postgres://` prefix is fine.

**Option B: local Postgres with Docker** (works offline)

```bash
docker run --name bbn-db -e POSTGRES_PASSWORD=bbn -p 5432:5432 -d postgres:16
```

Then `DATABASE_URL = postgresql://postgres:bbn@localhost:5432/postgres`. Start it again later with `docker start bbn-db`.

#### 5. Fill in `.env`

Open the `.env` you copied in step 1.

| Line | Required? | What goes there |
| --- | --- | --- |
| `DISCORD_TOKEN` | Yes | The bot token from step 2. |
| `BOT_OWNER_DISCORD_ID` | Yes | Your Discord user ID from step 2. This is how the bot will check if you're the owner. For several owners, separate the IDs with commas (`111, 222`), and all of them get bot ownerpermissions, but only the first one is mentioned when the bot tells people to contact the owner. |
| `DATABASE_URL` | Yes | The connection string from step 4. |
| `GEOPY_USERNAME` | No | Not required. A [GeoNames](https://www.geonames.org/login) username, with free web services enabled on its account page. Functions like `~time` won't work without this. |
| `WEBHOOK_URL` | No | Not required. A Discord webhook that gets a line for every command used. To add one: in your test server, **Edit Channel -> Integrations -> Webhooks -> New Webhook -> Copy Webhook URL**, and paste it here in quotes. Leave as `""` to skip logging to a webhook. |
| `type` to `client_x509_cert_url` | No | Unneeded. `client_secret.json` from step 3 covers this. |

#### 6. Run it and test it

```bash
# Activate the virtual environment
source venv/bin/activate        # Windows: venv\Scripts\activate
# Start the bot
python bot.py
```

If the bot prints something like `..has connected to the following guild: <your server> ... with prefix ~`, it is working! The bot will show as online on discord in a few seconds.
To stop the bot, use Ctrl+C on the terminal.
Make sure you don't paste your startup logs anywhere public - Startup currently prints your full `DATABASE_URL`, password included.

#### 7. Common commands to test the bot

**Try** `~help` and `~about` in your test server to see if the bot is awake.

**then, try these common commands**:

1. Ask in the BBN Discord for the puzzle sheet template. Make your own copy of the file, and share it with the service account (or set the sheet on "Anyone with the link can edit").
2. Run `~addperm Solver @everyone`, so you can use the solver commands.
3. Create a category `Test Hunt`, an archive category `Test Hunt Archive`, and a channel `#test-bot-spam` inside `Test Hunt`.
4. In `#test-bot-spam`, run `~tetherhydra <your sheet link>`.
5. Run `~chanhydra "Test Puzzle" "https://example.com"`. You should get a new channel, a new tab and a new Overview row.
6. In the new channel, run `~solvedhydra "ANSWER"`, then `~mtahydra` to move it to the archive.

If all the commmands work, congratulations! You have successfully installed your own local instance of BBN! You're now ready to contribute.

If you get stuck on anything, or have any doubts, please feel free to ask on the BBN discord. Just try not to send any secrets!

### Intents and permissions

#### Gateway intents

The bot turns the default intents on by itself in `bot.py`, but the two privileged ones must also be turned on in the Developer Portal (step 2), or the bot won't work.

| Intent | Privileged? | What it's for |
| --- | --- | --- |
| Default intents (servers, channels, messages, reactions, ...) | No | Seeing servers, channels, threads and roles, getting messages to run commands on, reacting to messages... |
| **Message Content** | Yes | Needed for reading the text of messages. |
| **Server Members** | Yes | The member list, finding people by name, listing a role's members, finding members two servers share... |

The bot doesn't use the Presence intent.

#### Discord permissions

**Administrator** is the simplest permission to grant for the bot to work, and is fine for a test server. Without it, give the bot's role these permissions:

| Permission | Usage |
| --- | --- |
| View Channels | Essentially everything. The bot must also be able to see every private category it works in. |
| Send Messages, Send Messages in Threads | Replies, solve updates, mirrored messages, etc. |
| Embed Links | BBN's responses are almost exclusively embeds. |
| Attach Files | Channel archive outputs, downloaded sheets, etc. |
| Read Message History | Archives, `~listpins`, `~watchcategoryhydra`, viewing replies to messages. |
| Add Reactions | ✅ on success, and the ✅/❌ confirm prompts. |
| Manage Channels | Creating, renaming, moving, sorting and deleting channels and categories (especially Hydra and Lion commands like `~mtahydra`, `~sortcat`, `~clonecat`, ...). |
| Manage Roles | Role commands, changing perms (`~addroletochan`, `~clonecat`). The bot's own role must be **above** the role it wants to edit. |
| Pin Messages, Manage Messages | **Pin Messages** for pinning and unpinning (`~pin`, `~pinme`, `~unpin`). **Manage Messages** for deleting its own messages, and deleting other people's messages for a few commands. |
| Create Public Threads, Manage Threads | `~threadhydra`, `~forumhydra`, and archiving a thread or post when its puzzle moves to the archive. |

### Hosting on GCloud

This guide sets up a private copy of Bot Be Named (BBN) on Google Cloud, for teams who want their own bot instance, covering how to make a small VM, install the bot and start it. Our instance of the bot (The Mathemagicians) is hosted with Google Cloud.

There are two sections, so follow the one for your team:

- **[For any team](#for-any-team)** is the full setup guide from scratch.
- **[For The Mathemagicians](#for-the-mathemagicians)** is a guide for tech to run a private BBN for MIT Mystery Hunt.

It is suggested you read the guide in its entirety before you start. Commands in this guide are to be done in an SSH window in the VM unless otherwise noted. Commands starting with `~` go in Discord.

#### For any team

##### Before you start

You need:

- A Google account, and a [Google Cloud project](https://console.cloud.google.com/) with billing turned on.
- **Manage Server** in your team's Discord server.
- A second Discord server to test in, because some steps must be done before you kick the public BBN. If your hunt server has never used the public BBN, you can skip this and add your private bot straight to the hunt server.

Your bot will need its own database, and you'll set up tethers, solver roles and custom commands again.

###### Cost

These are Google's prices in US dollars for Iowa (`us-central1`) in January 2027, before tax.

|  | One week | Full month |
| --- | --- | --- |
| `e2-micro` VM | $1.41 | $6.11 |
| External IP address | $0.84 | $3.65 |
| 20 GB standard disk | $0.18 | $0.80 |
| **Total** | **$2.43** | **$10.56** |

It may cost much less. Google's [free tier](https://docs.cloud.google.com/free/docs/free-cloud-features) gives each billing account one `e2-micro` VM and 30 GB of standard disk a month in `us-west1`, `us-central1` and `us-east1`. Beware that if you already have a VM there, it may be using that up, so making a new VM would cost the full amount. Also note that a stopped VM still pays for its disk, while a deleted one stops charging you.

###### `e2-small` for more memory

An `e2-small` has 2 GB of memory instead of 1 GB, and twice the steady CPU. It's worth it for archiving big channels and extra headroom, but the free tier won't include this.

|  | One week | Full month |
| --- | --- | --- |
| `e2-small` VM | $2.81 | $12.23 |
| External IP address | $0.84 | $3.65 |
| 20 GB standard disk | $0.18 | $0.80 |
| **Total** | **$3.84** | **$16.68** |

You can start on `e2-micro` and switch later (and vice versa). Stop the VM, press **Edit**, change the machine type and start it again.

Other `e2` tiers and VM types (e.g., `c4`) are available.

##### Part 1: Create the VM

Open the [VM list](https://console.cloud.google.com/compute/instances) in your project, and turn on the Compute Engine API if it asks. Press **Create instance**, set the options below and leave the rest as they are. Then press **Create**.

| Setting | Value |
| --- | --- |
| Name | Anything works, we will use `bbn-private` |
| Region | The place closest to the most solvers, we will use `us-central1` |
| Machine type | Chosen from above, e.g., `e2-micro` |
| Operating system | Debian GNU/Linux 12 (bookworm), x86/64 |
| Boot disk | Standard persistent disk, 20 GB |
| Firewall | Leave HTTP and HTTPS unticked |

When it's running, press **SSH** next to it. A terminal popup opens which gives you direct access to the VM. Run every command in this guide there, unless otherwise stated. You don't need an SSH key.

##### Part 2: Install the bot

Run these one block at a time.

1. Add 2 GB of swap, because 1 GB of RAM is rather tight for `e2-micro` (larger tiers can skip this).

   ```bash
   # Make a 2 GB swap file and turn it on
   sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
   # Keep it on after a reboot
   echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
   ```

2. Install the system packages, and make a `bbn` user for the bot to run as.

   ```bash
   sudo apt-get update && sudo apt-get install -y git nano python3-venv libicu72
   sudo useradd --create-home --home-dir /opt/bbn --shell /bin/bash bbn
   ```

3. Download the bot and install what it needs, including Python 3.12 and the archive tool. To run your own fork, see [Running your own fork](#running-your-own-fork) first, and look at the table below the code block.

   ```bash
   # Run everything up to EOF as the bbn user, and stop if a step fails
   sudo -iu bbn bash <<'EOF'
   set -e

   # Download the bot's code
   git clone --branch main https://github.com/PuzzleTechHub/bot-be-named.git

   # Install uv, which can download Python 3.12
   python3 -m venv uv-venv
   uv-venv/bin/pip install uv

   # Set up Python 3.12 and the packages the bot needs
   uv-venv/bin/uv venv --python 3.12 bot-be-named/venv
   uv-venv/bin/uv pip install --python bot-be-named/venv/bin/python -r bot-be-named/requirements.txt

   # Install the archive tool
   cd bot-be-named
   venv/bin/python scripts/install_dce.py

   # Create the settings file, to fill in during part 3
   cp .env.template .env
   EOF
   ```

To run different code, change the branch name and repo URL in the `git clone` part of that command, and leave the rest as it is. You can obtain the repo URL by navigating to its page on GitHub, pressing the green "Code" button, pressing HTTPS and copying the URL. Replace `my-branch` with your branch.

| Code to be run | Use this `git clone` part |
| --- | --- |
| `main` from the BBN repo | `git clone --branch main https://github.com/PuzzleTechHub/bot-be-named.git` |
| `main` from your fork | `git clone --branch main https://github.com/YOUR-NAME/bot-be-named.git` |
| A branch of your fork | `git clone --branch my-branch https://github.com/YOUR-NAME/bot-be-named.git` |

4. Set the bot up as a service. This won't start it.

   ```bash
   # Write everything up to EOF into the service file
   sudo tee /etc/systemd/system/bbn.service > /dev/null <<'EOF'
   [Unit]
   Description=Bot Be Named (private)
   # Wait for the network before starting
   Wants=network-online.target
   After=network-online.target

   [Service]
   # Run the bot as the bbn user, from its own folder
   User=bbn
   WorkingDirectory=/opt/bbn/bot-be-named
   ExecStart=/opt/bbn/bot-be-named/venv/bin/python bot.py
   # Show log lines straight away
   Environment=PYTHONUNBUFFERED=1
   # If the bot crashes, start it again after 10 seconds
   Restart=always
   RestartSec=10

   [Install]
   # Start when the VM does, once you enable the service in part 5
   WantedBy=multi-user.target
   EOF

   # Tell the VM about the new service
   sudo systemctl daemon-reload
   ```

##### Part 3: Add the credentials

The [setup steps](#before-you-start) earlier in this README explain how to make each one. Don't post them or commit them to GitHub.

| You need | How to get it |
| --- | --- |
| Discord bot token and your user ID | [Setup step 2](#2-create-the-discord-bot) |
| Google service account (`client_secret.json`). Download it onto your machine. | [Setup step 3](#3-create-the-google-service-account) |
| Database address | [Setup step 4](#4-set-up-a-database), option A. Choose **Session Pooler**, because a new VM doesn't have IPv6 |

1. Open the settings file. Fill in `DISCORD_TOKEN`, `BOT_OWNER_DISCORD_ID` and `DATABASE_URL`. [Setup step 5](#5-fill-in-env) explains the lines. Save with Ctrl+O and Enter, then close with Ctrl+X.

   ```bash
   sudo -u bbn nano /opt/bbn/bot-be-named/.env
   ```

2. Name your Google key file `client_secret.json` on your machine. Press **Upload file** at the top of the SSH window and choose it, then move it into place.

   ```bash
   sudo install -o bbn -g bbn -m 600 ~/client_secret.json /opt/bbn/bot-be-named/ && rm ~/client_secret.json
   ```

###### Sheet sharing

You can either set every hunt sheet you'll use to "Anyone with the link" can edit, or you can share every hunt sheet with the service account as an **Editor**. This shows the service account's email address:

```bash
sudo grep client_email /opt/bbn/bot-be-named/client_secret.json
```

##### Part 4: Test it

Use a test server that doesn't have the public BBN, otherwise both bots will answer. If your server hasn't used BBN before, feel free to skip the test server, and add your bot directly to the hunt server. If your server has BBN in it right now, **do not kick it yet.**

1. Invite your bot with the install link from [setup step 2](#2-create-the-discord-bot). It needs [these permissions](#discord-permissions).
2. Start it.

   ```bash
   sudo systemctl start bbn
   ```

3. Check the log. It should say that your bot has connected to your test server.

   ```bash
   sudo journalctl -u bbn -n 50 --no-pager
   ```

4. Give yourself a solver role with `~addperm Solver @role`, then try the commands below with a copy of your sheet. There are similar steps in [Common commands to test the bot](#7-common-commands-to-test-the-bot).
   - `~chantether <sheet link>` and `~showtether`
   - `~chanhydra "Test Puzzle"` and `~threadhydra "Test Thread"`
   - `~solvedhydra "ANSWER"` and `~mtahydra`

##### Part 5: Adding it to your hunt server

**If the public BBN is in your server, kicking it deletes that server's tethers, solver roles, custom commands and prefix from its database.** Write down anything you want to keep first. Your sheets and channels aren't touched.

1. Kick the public BBN from your server, so the two bots don't both answer `~` commands.
2. Invite your bot. Drag its role above every role it has to manage, and give it access to your private categories.
3. Set the bot to start whenever the VM does.

   ```bash
   sudo systemctl enable --now bbn
   ```

4. Run `~help`. You should get exactly one reply.
5. Set up your noted solver roles, tethers and custom commands.

The same rule applies to your own bot: if you kick it while it's running, it deletes that server's data. To remove it for a while and keep the data, stop it first with `sudo systemctl stop bbn`.

##### Running your own fork

To make your own changes, [fork BBN](https://github.com/PuzzleTechHub/bot-be-named/fork) first. A fork is your team's own copy of the code. It's still public on GitHub, so never commit secrets to it. You can also run your fork's `main` without changing anything.

Run this section's commands on your own computer, using your fork's URL. To get the URL, open your fork on GitHub, click the green **Code** button, then **HTTPS**, and copy the link.

The steps below put your changes on a branch and run the VM from that branch. Committing to `main` is also fine.

1. Download your fork and make the branch.

   ```bash
   git clone https://github.com/YOUR-NAME/bot-be-named.git
   cd bot-be-named
   git switch -c my-branch # my-branch is an example, any name is okay. Skip this command if you want to commit to main
   ```

2. Make your changes, then commit the files you changed.

   ```bash
   git add modules/lion/cog.py
   git commit -m "Say what you changed"
   ```

3. Push the branch. If you committed to `main`, change `my-branch` to `main` here and in step 4.

   ```bash
   git push -u origin my-branch
   ```

4. In part 2, step 3, change the start of the command to use your fork and branch.

   ```bash
   git clone --branch my-branch https://github.com/YOUR-NAME/bot-be-named.git
   ```

Never commit `.env` or `client_secret.json`. Git already ignores both.

##### Updating the bot

This gets the latest code from the branch/fork your VM is using, then restarts the bot.

```bash
# Get the latest code, then install any new packages
sudo -iu bbn bash -c 'cd bot-be-named && git pull --ff-only && ~/uv-venv/bin/uv pip install --python venv/bin/python -r requirements.txt'

# Restart the bot so it uses them
sudo systemctl restart bbn
```

Changes to `main` don't reach your branch/fork until you merge them in.

##### If something breaks

| Problem | What to do |
| --- | --- |
| The bot is stuck or offline | `sudo systemctl restart bbn` |
| You need to see the error | `sudo journalctl -u bbn -n 50 --no-pager` |
| The log says `PrivilegedIntentsRequired` | Turn on both intents in [setup step 2](#2-create-the-discord-bot) |
| The log says "Network is unreachable" | Use the Session Pooler address for `DATABASE_URL` |
| It can't connect to a Supabase database that used to work | Free projects pause when they aren't used. Restore yours in the Supabase dashboard |
| It can't open a sheet | Share that sheet with the address from part 3 as an Editor or let anyone with the link edit |
| Every command gets two replies | The public BBN is still in the server, or a second copy of your bot is running |
| It's slow or keeps restarting | Check the memory with `free -m`. If it's full, stop the VM, and restart it. Consider upgrading the machine type to `e2-small`. |

Check logs for passwords before you share them. If you're stuck, ask in the BBN Discord.

##### Switching back

1. Stop the bot.

   ```bash
   sudo systemctl disable --now bbn
   ```

2. Kick it from your server, and invite the public BBN back.
3. In the VM list, tick `bbn-private` and press **Delete**. This also deletes its disk and the credentials on it, and can't be undone. This stops the billing.
4. Delete the service account's key in Google Cloud. You can make a new one next time.

Your bot's data stays in your database, so it's there next time if you keep the Supabase project.

#### For The Mathemagicians

This is a guide for future tech to boot our private instance of the bot for MIT Mystery Hunt. We swap the public BBN in our hunt server for a private bot. It runs on its own VM, from its own branch of the BBN repo, so we can add ad hoc features without affecting anyone else.

|  | Public bot | Private bot |
| --- | --- | --- |
| VM | `bbn` | `bbn-private` |
| Branch | `main` | For the upcoming hunt as of writing it is [`mh27`](https://github.com/PuzzleTechHub/bot-be-named/tree/mh27) |
| Database | Prod | Also prod |
| Updates | Automatic on every push to `main` | By hand |

**Never kick either bot from a server while it's running.** Since both bots share the same database, any of them that get kicked deletes our server's tethers, roles and custom commands from the database. Stop the bot before kicking it.

##### Step 1: Make the branch

`mh27` already exists, so skip this for Mystery Hunt 2027. For future Mystery Hunts, simply change the branch name created below. You need push access to the BBN repo.

```bash
# Start from the latest main
git clone https://github.com/PuzzleTechHub/bot-be-named.git
cd bot-be-named
git switch -c mh27

# Make your changes, then commit the files you changed, for example here, we prevent lion commands from being used
git add modules/lion/cog.py
git commit -m "Say what you changed"

# Push the branch. This doesn't affect the public bot
git push -u origin mh27
```

##### Step 2: Set up the VM

Follow [part 1](#part-1-create-the-vm), [part 2](#part-2-install-the-bot) and [part 3](#part-3-add-the-credentials) of the guide above, with these changes:

- **Part 1:** name the VM `bbn-private`, and make it in The Mathemagicians project.
- **Part 2, step 3:** change the `git clone` line to use our branch:

  ```bash
  git clone --branch mh27 https://github.com/PuzzleTechHub/bot-be-named.git
  ```

- **Part 3, step 1:** copy the public bot's `.env` as shown below, instead of filling in a blank one. Then carry on from step 2 there. Don't make a new bot or database.

###### Copy `.env` from the public bot

This file holds the public bot's secrets, so ask Tim before you copy it.

1. Open an SSH window for `bbn`, and put a copy of the file in your home folder. The public bot has to be running for this to work.

   ```bash
   sudo install -m 600 -o "$USER" /proc/$(systemctl show bbn -p MainPID --value)/cwd/.env ~/prod.env && echo ~/prod.env
   ```

2. Press **Download file** at the top of the SSH window, and enter the path that the Step 1 command printed.
3. Open an SSH window for `bbn-private`. Press **Upload file** and choose `prod.env`, then move it into place.

   ```bash
   sudo install -o bbn -g bbn -m 600 ~/prod.env /opt/bbn/bot-be-named/.env && rm ~/prod.env
   ```

4. Still on `bbn-private`, open the file and change `DISCORD_TOKEN` to the private bot's token, which our tech team has. **Don't skip this**, or a second copy of the public bot will start and answer every command twice. Leave `DATABASE_URL` as it is.

   ```bash
   sudo -u bbn nano /opt/bbn/bot-be-named/.env
   ```

5. Delete `prod.env` from your computer, and use this command to delete it from `bbn`:

   ```bash
   rm ~/prod.env
   ```

##### Step 3: Test it

Follow [part 4](#part-4-test-it) in a server the public bot isn't in. Then stop the private bot until you're ready to switch:

```bash
sudo systemctl stop bbn
```

##### Step 4: Switch over

This takes the public bot offline in every server for a few minutes. Nobody should push to `main` until step 3 below is done, because pushing restarts the public bot.

Open an SSH window for each VM. The service is called `bbn` on both, so check the VM's name in the prompt before every command.

1. On `bbn`, stop the public bot. The second command must say `inactive`.

   ```bash
   sudo systemctl stop bbn
   systemctl is-active bbn
   ```

2. Kick the public bot from TM.
3. On `bbn`, start the public bot again for everyone else.

   ```bash
   sudo systemctl start bbn
   ```

4. Invite the private bot. Drag its role above every role it has to manage, and give it permissions similar to [the ones listed above](#discord-permissions).
5. On `bbn-private`, start the private bot and set it to start whenever the VM does.

   ```bash
   sudo systemctl enable --now bbn
   ```

6. Run `~help` and `~showtether`. Each should get exactly one reply.

##### Updating the private bot

Push your changes to `mh27`, then follow [Updating the bot](#updating-the-bot) on `bbn-private`. Changes to `main` don't reach `mh27` until you merge them in. To do that, run these on your own computer first:

```bash
git switch mh27
git pull
git merge origin/main
git push
```

##### After Mystery Hunt

1. On `bbn-private`, stop the private bot. The second command must say `inactive`.

   ```bash
   sudo systemctl disable --now bbn
   systemctl is-active bbn
   ```

2. Kick the private bot from the hunt server.
3. Invite the public bot back, and run `~reloaddatabasecache` so it picks up the changes made during hunt.
4. In the VM list, tick `bbn-private` and press **Delete**. This can't be undone, and don't delete production. Check twice.
5. Delete the service account key you made for this VM in Google Cloud.

### Hosting on Fly.io

You can also use [Fly.io](https://dev.to/denvercoder1/hosting-a-python-discord-bot-for-free-with-flyio-3k19) for the bot hosting. Fly.io used to have a [free tier](https://fly.io/docs/about/pricing/#legacy-hobby-plan) as long as your monthly cost was below 5 USD.

You can set up automatic Continuous Deployment (CD) on Fly.io. [Follow the instructions here](https://dev.to/denvercoder1/hosting-a-python-discord-bot-for-free-with-flyio-3k19)

### Hosting on Heroku and Heroku Postgres
The instructions for [hosting on Heroku](https://medium.com/@linda0511ny/create-host-a-discord-bot-with-heroku-in-5-min-5cb0830d0ff2) are linked. You may need the [heroku CLI client for hosting](https://medium.com/analytics-vidhya/how-to-install-heroku-cli-in-windows-pc-e3cf9750b4ae).

If you're using Heroku's PostgresSQL add-on instead, first [install the add-on](https://elements.heroku.com/addons/heroku-postgresql) then [set it up](https://devcenter.heroku.com/articles/heroku-postgresql) to attach your app to the Postgres. Now you can look at `Heroku - Dashboard - Resources - Add Ons` to look at the app on Heroku, and copy the URI given from Postgres add-on to the respective line in the `.env file`

If you have github + heroku, using Heroku's [Github integration](https://devcenter.heroku.com/articles/github-integration) allows you to automatically push Github pushes to also deploy on Heroku. (Using `git push` to push to both Github and Heroku)

When deploying on heroku, any variables stored in .env locally cannot be pushed to any public repos. It's advisable to use [Heroku Config Vars](https://devcenter.heroku.com/articles/config-vars) to store them.

### Other useful notes

While only the above are necessary to run the code when deployed, some OSes might require additional installations to also run locally.

For example, on Ubuntu, you also need -
```bash
sudo apt-get install postgresql-client-common postgresql-client
```

## Current Modules

- [Admin](./modules/admin) for administrator commands
- [Archive](./modules/archive) for downloading channel/category/server contents into a Zip file
- [Channel Mirror](./modules/mirror) for mirroring messages from one channel to another
- [Custom Command](./modules/custom_command) for making custom commands in different servers
- [Discord](modules/discord) for discord utility commands (e.g. roles, stats)
- [Discord Channel Management](./modules/discord_channel_management) for cloning, creating, and moving channels
- [Discord Role Management](./modules/discord_role_management) for managing roles and similar
- [Error Logging](./modules/error_logging) for printing error logs
- [Help](./modules/help) is an updated help command which automatically pulls docstrings for `~help`
- [Hydra](./modules/hydra) is the current "Google Sheets-Discord" module.
- [Lion](./modules/lion) is the old "Google Sheets-Discord" module.
- [Lookup](./modules/lookup) for Nutrimatic and similar puzzle-hunt lookups
- [Misc](./modules/misc) for misc. random (fun) commands
- [Sheets](./modules/sheets) for working with Google Sheets during puzzlehunts
- [Time](./modules/time) for finding the time anywhere in the world

## Acknowledgements

The majority of this bot was written by [TheOriginalSoni](https://github.com/TheOriginalSoni).

Significant portions of the bot were written by [Kevslinger](https://github.com/kevslinger) (early modules), [Pete Cao](https://github.com/petecao) (Lion module) and [c12](https://github.com/aleaffallingintothedarkness-c12) (Hydra module).

There are multiple repositories and code that BBN borrowed code from. Further info is included in respective modules.

Channel archives are made with [DiscordChatExporter](https://github.com/Tyrrrz/DiscordChatExporter) by [Oleksii Holub (Tyrrrz)](https://github.com/Tyrrrz), used under the MIT License. BBN doesn't include it, but downloads it from a pinned release. See the [Archive module](./modules/archive) for details.

## Contributing/Issues

See [Contributing.MD](/.github/CONTRIBUTING.md) for the full contribution guidelines. No AI, be on discord, be a human.

Join the discord for any issues, improvements or answers. **If you are unable to join the discord, contact [TheOriginalSoni](https://github.com/TheOriginalSoni) (`@talesfromtim` on discord).**
