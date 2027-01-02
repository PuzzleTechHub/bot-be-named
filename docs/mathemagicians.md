# Private BBN for The Mathemagicians

This is a guide for future tech to boot our private instance of the bot for MIT Mystery Hunt. We swap the public BBN in our hunt server for a private bot. It runs on its own VM, from its own branch of the BBN repo, so we can add ad hoc features without affecting anyone else.

|  | Public bot | Private bot |
| --- | --- | --- |
| VM | `bbn` | `bbn-private` |
| Branch | `main` | For the upcoming hunt as of writing it is [`mh27`](https://github.com/PuzzleTechHub/bot-be-named/tree/mh27) |
| Database | Prod | Also prod |
| Updates | Automatic on every push to `main` | By hand |

**Never kick either bot from a server while it's running.** Since both bots share the same database, any of them that get kicked deletes our server's tethers, roles and custom commands from the database. Stop the bot before kicking it.

## Step 1: Make the branch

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

## Step 2: Set up the VM

Follow [part 1](../README.md#part-1-create-the-vm), [part 2](../README.md#part-2-install-the-bot) and [part 3](../README.md#part-3-add-the-credentials) of the [main hosting guide](../README.md#hosting-on-gcloud), with these changes:

- **Part 1:** name the VM `bbn-private`, and make it in The Mathemagicians project.
- **Part 2, step 3:** change the `git clone` line to use our branch:

  ```bash
  git clone --branch mh27 https://github.com/PuzzleTechHub/bot-be-named.git
  ```

- **Part 3, step 1:** copy the public bot's `.env` as shown below, instead of filling in a blank one. Then carry on from step 2 there. Don't make a new bot or database.

### Copy `.env` from the public bot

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

## Step 3: Test it

Follow [part 4](../README.md#part-4-test-it) in a server the public bot isn't in. Then stop the private bot until you're ready to switch:

```bash
sudo systemctl stop bbn
```

## Step 4: Switch over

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

4. Invite the private bot. Drag its role above every role it has to manage, and give it permissions similar to [the ones listed in the README](../README.md#discord-permissions).
5. On `bbn-private`, start the private bot and set it to start whenever the VM does.

   ```bash
   sudo systemctl enable --now bbn
   ```

6. Run `~help` and `~showtether`. Each should get exactly one reply.

## Updating the private bot

Push your changes to `mh27`, then follow [Updating the bot](../README.md#updating-the-bot) on `bbn-private`. Changes to `main` don't reach `mh27` until you merge them in. To do that, run these on your own computer first:

```bash
git switch mh27
git pull
git merge origin/main
git push
```

## After Mystery Hunt

1. On `bbn-private`, stop the private bot. The second command must say `inactive`.

   ```bash
   sudo systemctl disable --now bbn
   systemctl is-active bbn
   ```

2. Kick the private bot from the hunt server.
3. Invite the public bot back, and run `~reloaddatabasecache` so it picks up the changes made during hunt.
4. In the VM list, tick `bbn-private` and press **Delete**. This can't be undone, and don't delete production. Check twice.
5. Delete the service account key you made for this VM in Google Cloud.
