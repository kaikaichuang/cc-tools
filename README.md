# cc-tools

給 Claude Code 用的小工具。不需要 sudo，只用 Python 3（3.7 以上）內建套件。三個工具可以分開裝：

- **ccs**：用選單進入 Claude Code session，或把用不到的 session 封存起來。
- **cci**：在 zsh 打一句描述，按 Alt+I，Claude 把它換成一行指令。
- **ccline**：status line 顯示 context 用量和 prompt cache 還剩多久變 cold。

## ccs：管理 Claude Code session

用一個選單進入 session，不用自己判斷該用 `claude -r` 還是 `claude attach`；也能把用不到的 session 封存起來。被封存的 session 不會出現在 `/resume` 清單裡，但不會被刪除，隨時可以還原。封存的檔案放在 `~/.local/share/ccs/`（可以用 `CCS_DIR` 改位置）。

舊名稱 `cc-archive` 目前還能用，它直接指向 `ccs`。

### 在終端機使用

```bash
ccs                 # 互動選單（列出目前資料夾的 session）
ccs ID...           # 封存，ID 打前幾碼就可以
ccs -l              # 列出已封存的 session
ccs -r ID...        # 還原，或取消「關閉後封存」
ccs --restore-all   # 還原所有專案的所有已封存 session
ccs --update        # 更新到最新版（git pull，再執行 install.sh）
ccs --uninstall     # 解除安裝（見下方）
ccs -p DIR ...      # 對別的專案資料夾操作
ccs -f ID           # 無法判斷 session 是否還開著時，確定沒在用才強制封存
```

選單操作：上下鍵選擇、`Ctrl+A` 封存／還原（再按一次就復原）、`Enter` 進入該 session、`q` 離開。

按 `Enter` 時會自動選擇不會產生副本的進入方式：

| session 的狀態 | Enter 會執行 |
|---|---|
| 正在背景跑 | `claude attach <id>` |
| 在另一個 claude 視窗開著 | 不進入，提示你切到那個視窗 |
| 沒有在跑 | `claude --resume <id>` |

| 標記 | 意思 |
|---|---|
| `[A]` | 已封存 |
| `[P]` | 該 session 還開著，關閉後會自動封存 |
| ` * ` | 正在某個 claude 裡開著 |

還開著的 session 不能直接搬移，因為 Claude 還在寫入它。這種 session 會先被標成 `[P]`，等那個 claude 關掉之後，在下一次啟動 claude 或執行 `ccs` 時才封存。不會留下任何背景程式。

判斷 session 是否還開著，靠的是 Claude 的 `~/.claude/sessions/<pid>.json` 紀錄，另外要求檔案至少 10 秒沒有寫入。

如果這份紀錄不存在、格式看不懂，或重讀幾次仍讀不到（Claude 隨時在改寫它），ccs 就當作「無法判斷」，什麼都不會自動搬。手動封存時它會停下來提醒你；你確定沒有 claude 在用那個 session，才用 `ccs -f ID` 強制封存。檔案很久沒寫入，不代表 claude 已經關掉，所以不會拿這點來判斷。

搬移是「全有或全無」：一個 session 的檔案只要有一個搬失敗，已經搬過去的會全部搬回原處，不會拆成兩半。

### 自動清掉 Claude 產生的對話副本

如果離開 Claude 時還有 agent 在背景跑（例如按兩次 Ctrl+C），Claude Code 會把對話交給一個新的背景 session 繼續，於是 `/resume` 裡會多出一份同樣標題的副本，例如「(2)」。

ccs 每次執行時（外掛會在每次啟動 Claude 時也跑一次），會把這些副本封存起來，同一段對話只留下最完整的那一份：訊息最多的那份，一樣多時留最新的那份。所以就算你不小心在副本裡繼續聊，留下的也會是那一份。

- 只處理 Claude 自動產生的副本，這種副本的原檔裡會有一筆 `continued-in` 紀錄。你用 `/branch`、`--fork-session` 刻意開的分支不會被動到。
- 還開著的副本不會被動。
- 被封存的副本可以用 `ccs -r ID` 還原。手動還原過的 session，之後不會再被自動封存。

### 在 Claude 裡使用（外掛）

```
/archive              這個 session 關閉後封存（/unarchive 取消）
/archive ID           立刻封存另一個 session
/archive list         列出這個專案的 session
/unarchive ID         還原
/unarchive list       列出已封存的 session
```

## cci：Alt+I 叫 Claude 產生指令

仿 VS Code terminal 的 Ctrl+I（Copilot inline chat），但用你自己的 Claude Code，任何 terminal 都能用。Ctrl+I 在 terminal 裡等於 Tab，所以改用 Alt+I。

```
找出目前資料夾下最大的10個子資料夾      ← 打描述，按 Alt+I
du -sh -- *(ND/) 2>/dev/null | sort -rh | head -n 10      ← 約 2–3 秒後換成指令，確認後按 Enter
```

- prompt 移植自 Copilot：同樣的規則與範例，並附上 shell、目前目錄、上一個指令，以及在 tmux 裡時畫面最後 40 行（上一個指令的輸出）。
- `{commit_id}` 這種大括號是要你自己填的地方；模型不確定時不改你的命令列，改在下方顯示原因。
- 用 `claude -p --model sonnet`，不存 Claude session、不給任何工具，它不會自己執行東西。
- 每次問答都記在 `~/.local/share/cci/history.jsonl`（可以用 `CCI_DIR` 改位置），一行一筆：時間、目錄、git branch、問題、回答。
- 想讓它知道這台機器的事，寫在同一個資料夾的 `notes.txt`，例如 `Large data lives in /data1/kevin (a separate disk).`

需要 zsh 和已登入的 Claude Code。

## ccline：status line（context 用量 + cache 倒數）

```
ctx: 70k/1000k (7%) | cache: warm 52m left (sent 12:23)
```

- `ctx`：這個 session 用了多少 context。
- `cache`：仿 VS Code 的倒數。主 agent 每送一次 request 就從 TTL（通常 60 分鐘）重新倒數，包括 subagent 結果回來後主 agent 送的那次；subagent 自己的 request 不算。剩 10 分鐘內變黃、5 分鐘內變紅，過了顯示 `cache: cold (last HH:MM)`。
- 時間取自 session transcript 裡主 agent 最後一筆 `api-request` 紀錄。Claude Code 給 status line 的 `prompt_cache.expires_at` 會漏掉 subagent 回來後的 request，中斷後還會變成空的，所以不用它。
- 每 5 秒更新一次。每次 cache 被重新計時，會在 `~/.local/share/ccline/cache.log`（可以用 `CCLINE_DIR` 改位置）記一行，方便查是什麼讓它重新計時。

## 安裝（新機器，不需要 sudo）

```bash
git clone https://github.com/kaikaichuang/cc-tools ~/.local/share/cc-tools
~/.local/share/cc-tools/install.sh               # 逐一詢問要不要裝 ccs、cci、ccline
~/.local/share/cc-tools/install.sh ccs           # 只裝 ccs
~/.local/share/cc-tools/install.sh cci ccline    # 只裝 cci 和 ccline
```

- ccs：把 `bin/` 裡的工具連結到 `~/.local/bin`。如果 `~/.local/bin` 不在 PATH 裡，它會告訴你要加哪一行。
- cci：在 `~/.zshrc` 最後加一行 `source .../cci/cci.zsh`。重跑不會重複加。
- ccline：在 `~/.claude/settings.json` 設定 `statusLine`，指向 repo 裡的 `statusline/ccline.py`，其他設定不動。原本有別的 status line 的話，舊的 settings 會留在 `settings.json.bak-ccline`。下次啟動 claude 生效。

外掛（選用）：在 Claude 裡輸入

```
/plugin install ccs --marketplace kaikaichuang/cc-tools
```

如果 repo 是私人的，該機器要先有 GitHub 的存取權限（SSH key 或 token）。

## 解除安裝

```bash
ccs --uninstall
```

會依序：

1. 把所有已封存的 session 搬回 Claude 原本的資料夾，`/resume` 又看得到它們。
2. 取消所有「關閉後封存」的標記。
3. 移除 ccs 外掛和 `cc-tools` marketplace。
4. 移除 `~/.local/bin` 裡指向 cc-tools 的指令。
5. 刪掉 ccs 的資料夾。只刪 ccs 自己建的東西，有其他檔案就留著並告訴你。

任何一個 session 搬不回去，就會在刪除任何東西之前停下來。cc-tools 的程式碼本身不會被刪，完成後會印出刪除它的指令。

cci：刪掉 `~/.zshrc` 裡標著 `# cci` 的那一行。問答紀錄留在 `~/.local/share/cci/`，不要的話自己刪。

ccline：刪掉 `~/.claude/settings.json` 裡的 `statusLine`（或用 `/statusline` 換成別的）。紀錄留在 `~/.local/share/ccline/`。

## 從 cc-archive 升級

```bash
cc-archive --update                       # 舊版的 --update 只會 git pull
~/.local/share/cc-tools/install.sh        # 建立 ccs 指令，並把封存資料搬到 ~/.local/share/ccs
claude plugin uninstall cc-archive@cc-tools && claude plugin install ccs@cc-tools   # 有裝外掛才需要
```

## 更新

```bash
ccs --update                                          # CLI（也會一起更新 cci、ccline 的程式碼）
claude plugin update ccs@cc-tools                     # 外掛，之後在 Claude 裡執行 /reload-plugins
git -C ~/.local/share/cc-tools pull                   # 沒裝 ccs 時用這個更新
```

cci 和 ccline 直接執行 repo 裡的檔案，所以更新程式碼就生效，不必重跑 `install.sh`。

## 開發

```bash
python3 -m unittest discover -s tests                 # ccs、cci、ccline 測試（用假的 HOME 和假的 claude，不會碰到真的 session）
claude plugin validate plugins/ccs
(cd plugins/ccs && claude plugin test .)              # 外掛測試
```

`ccs` 讀的是 Claude Code 沒有公開的內部格式：

- `~/.claude/projects/<專案>/<id>.jsonl`
- 標題紀錄：`custom-title` 優先於 `ai-title`
- `~/.claude/sessions/<pid>.json`：記錄哪些 session 正開著

Claude Code 改版後如果出問題，先跑一次測試；確定是格式變了，就照新格式修好再 push，其他機器 `--update` 就會拿到修正。

如果 Claude Code 之後內建了封存功能，執行 `ccs --restore-all` 把所有 session 還原，再停用這個工具即可。

另外，Claude Code 的 `cleanupPeriodDays` 設定（預設 30 天）會自動刪除太久沒動的 session。想長期保留的話，可以把這個值調大。ccs 封存的 session 不在 `~/.claude` 裡，不會被這個設定刪掉；還原時會把檔案時間更新成現在，避免一還原就被清掉。
