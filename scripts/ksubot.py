import asyncio
import os
import random
import re
import sys, json
from pathlib import Path
from telebot import asyncio_helper
from telebot.asyncio_helper import ApiTelegramException
from telebot.async_telebot import AsyncTeleBot
from telebot.types import (InputMediaDocument, InputRichBlockDetails, InputRichBlockDocument,
                           InputRichBlockParagraph, InputRichBlockPreformatted, InputRichBlockSectionHeading,
                           InputRichMessage,InputRichBlockButtons, RichBlockCaption, RichTextBold, RichMessageButton)

BOT_TOKEN = os.environ.get("BOT_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")
MESSAGE_THREAD_ID = os.environ.get("MESSAGE_THREAD_ID")
DEVELOPING_THREAD_ID = os.environ.get("DEVELOPING_THREAD_ID")
RUN_URL = os.environ.get("RUN_URL")
TITLE = os.environ.get("TITLE")
VERSION = os.environ.get("VERSION")
BRANCH = os.environ.get("BRANCH")

API_ID = 21724
API_HASH = "3e0cb5efcd52300aec5994fdfc5bdc16"

BOT_API_BASE_URL = "http://127.0.0.1:8081"

asyncio_helper.API_URL = f"{BOT_API_BASE_URL}/bot{{0}}/{{1}}"
asyncio_helper.FILE_URL = f"{BOT_API_BASE_URL}/file/bot{{0}}/{{1}}"
asyncio_helper.REQUEST_TIMEOUT = 350

GITHUB_EVENT = json.loads(open(os.environ.get("GITHUB_EVENT_PATH"), "r").read())
GITHUB_REF_TYPE = os.environ.get("GITHUB_REF_TYPE")
GITHUB_SERVER_URL = os.environ.get("GITHUB_SERVER_URL")
GITHUB_REPOSITORY = os.environ.get("GITHUB_REPOSITORY")
GITHUB_SHA = os.environ.get("GITHUB_SHA")
commits = GITHUB_EVENT.get('commits', [])

commit_message = ''
commit_url = ''
commit_label = ''

def format_commit_messages(commits):
    commits_to_show = commits[::-1]
    message = commits_to_show[0]['message'].strip() + ' by ' + commits_to_show[0]['author']['username']
    other = len(commits_to_show) - 1
    if other:
        message += f'\n(other {other} commits)'
    return message

try:
    if commits:
        commit_message = format_commit_messages(commits)
    elif 'head_commit' in GITHUB_EVENT:
        commit_message = f'{GITHUB_EVENT["head_commit"]["message"].strip()}'
    else:
        commit_message = f'(no commit message)'
except IndexError:
    print("[!] IndexError Found! try another way to get commit...")
    try:
        if 'head_commit' in GITHUB_EVENT:
            commit_message = f'{GITHUB_EVENT["head_commit"]["message"].strip()}'
    except:
        from traceback import print_exc
        print_exc()
        commit_message = f'(no commit message)'
except:
    from traceback import print_exc
    print_exc()
    commit_message = f'(Unexpected Error! So no commit message)'

if len(commits) > 1:
    commit_url = GITHUB_EVENT['compare']
    commit_label = 'Compare'
else:
    commit_url = f"{GITHUB_SERVER_URL}/{GITHUB_REPOSITORY}/commit/{GITHUB_SHA}"
    commit_label = 'Commit'

MAIN_UPDATED_MSG = [
    "main branch updated, manager in there may outdated",
    "main 分支已更新，此 topic 的管理器可能已过时",
]

async def start_bot_api():
    print("[+] Starting Telegram Bot API")
    import subprocess
    import tempfile
    global process, bot_api_log
    fd, bot_api_log = tempfile.mkstemp(prefix='ksubot-thumbnail-', suffix='.log')
    os.close(fd)
    process = subprocess.Popen(["./telegram-bot-api-binary", f"--api-id={API_ID}", f"--api-hash={API_HASH}",
                                "--local", "--verbosity=3", f"--log={bot_api_log}"])
    

async def wait_for_bot_api():
    import aiohttp
    await start_bot_api()
    print("[+] Waiting for Telegram Bot API to start...")
    async with aiohttp.ClientSession() as session:
        for count in range(30):
            try:
                async with session.get(f"{BOT_API_BASE_URL}/bot{BOT_TOKEN}/getMe") as response:
                    if response.status < 500:
                        print("[+] Telegram Bot API started")
                        break
            except:
                print("Still wait..." + str(count))
                await asyncio.sleep(1)
                pass
        else:
            process.kill()
            print("[-] Failed to start Telegram Bot API")
            exit(1)
        return
        

def get_rich_message():
    blocks = [
        InputRichBlockSectionHeading(text=RichTextBold(TITLE), size=1),
        InputRichBlockParagraph(text=f"Branch: {BRANCH} · #ci_{VERSION}"),
        InputRichBlockPreformatted(text=commit_message),
    ]
    links = []
    if commit_url:
        links += [RichMessageButton(text=RichTextBold(text=commit_label), url=commit_url,style="primary")]
    links += [RichMessageButton(text=RichTextBold(text="Workflow run"), url=RUN_URL,style="success")]
    blocks.append(InputRichBlockButtons(buttons=links))
    if BRANCH != "main" and GITHUB_REF_TYPE != "tag":
        blocks.append(InputRichBlockParagraph(text=RichTextBold("⚠️⚠️DEV VERSION, PLEASE BACKUP BEFORE INSTALLATION⚠️⚠️")))
        blocks.append(InputRichBlockParagraph(text=RichTextBold("⚠️⚠️测试版，安装前请备份⚠️⚠️")))
    return InputRichMessage(blocks=blocks)

def get_main_updated_message():
    return InputRichMessage(blocks=[InputRichBlockParagraph(text=line) for line in MAIN_UPDATED_MSG],
                            skip_entity_detection=True)

ARCH_PATTERNS = {
    r'arm64|aarch64': 'arm64-v8a',
    r'armv7|armeabi': 'armeabi-v7a',
    r'x86_64|amd64': 'x86_64',
    r'x86|i686': 'x86',
    r'riscv64': 'riscv64',
}

def detect_arch_from_filename(apk_path):
    """Detect architecture from APK filename"""
    name = os.path.splitext(os.path.basename(apk_path))[0].lower()

    for pattern, arch in ARCH_PATTERNS.items():
        if re.search(pattern, name):
            return arch
    return None

def get_document_caption(apk_path):
    arch = detect_arch_from_filename(apk_path)
    wear = detect_ui_from_filename(apk_path) == 'Wear OS'
    debug = apk_path.lower().endswith("-debug.apk")
    if debug:
        if wear:
            return RichBlockCaption(text=["WearOS(非必要请勿下载)\nWear OS(do not download if not necessary)"])
        else:
            return RichBlockCaption(text=["手机端 (非必要请勿下载)\nMobile(do not download if not necessary)"])
    if arch is None:
        return RichBlockCaption(text=[RichTextBold("universal"), " (通用包/Universal Package)"])
    if arch == 'arm64-v8a':
        if wear:
            # Wear devices run 32-bit userspace on a 64-bit kernel, so the arm64 build is not the one to recommend.
            return RichBlockCaption(text=[RichTextBold(arch), " (仅 64 位用户空间设备)\n(64-bit userspace devices only)"])
        return RichBlockCaption(text=[RichTextBold(arch), " (推荐大多数设备安装)\n(Recommended for most of devices)"])
    if arch == 'armeabi-v7a' and wear:
        return RichBlockCaption(text=[RichTextBold(arch), " (推荐大多数 Wear 设备)\n(Recommended for most Wear devices)"])

    return RichBlockCaption(text=RichTextBold(arch))

UI_PATTERNS = {
    r'wear': 'Wear OS',
    # todo,not implemented yet
    # r'miuix': 'MiUIX',
    # r'md3': 'Material Design 3',
    # r'coui': 'COUI',
}


def detect_ui_from_filename(apk_path):
    name = Path(apk_path).name.lower()
    for pattern, ui in UI_PATTERNS.items():
        if re.search(pattern, name):
            return ui
    return None


def get_release_document_blocks(files):
    assets = Path(__file__).resolve().parents[1] / '.github' / 'assets'
    phone_docs, wear_docs = [], []
    debug_docs = []
    for file in files:
        path = Path(file)
        debug = path.name.lower().endswith("-debug.apk")
        wear = detect_ui_from_filename(path) == 'Wear OS'
        thumbnail = None if debug else (assets / ('manager-wear-release.jpg' if wear else 'manager-release.jpg')).as_uri()
        doc = InputRichBlockDocument(
            document=InputMediaDocument(media=path.resolve().as_uri(), thumbnail=thumbnail),
            caption=get_document_caption(file),
        )
        if debug:
            debug_docs.append(doc)
            continue
        if wear:
            wear_docs.append(doc)
            continue
        phone_docs.append(doc)
    if wear_docs:
        phone_docs.append(InputRichBlockDetails(
            summary=RichTextBold("Wear OS"),
            blocks=wear_docs,
        ))
    if debug_docs:
        phone_docs.append(InputRichBlockDetails(
            summary=RichTextBold("Debug Builds"),
            blocks=debug_docs,
        ))
    return phone_docs


def check_environ():
    global CHAT_ID, MESSAGE_THREAD_ID, DEVELOPING_THREAD_ID
    if BOT_TOKEN is None:
        print("[-] Invalid BOT_TOKEN")
        exit(1)
    if CHAT_ID is None:
        print("[-] Invalid CHAT_ID")
        exit(1)
    else:
        try:
            CHAT_ID = int(CHAT_ID)
        except:
            pass
    if RUN_URL is None:
        print("[-] Invalid RUN_URL")
        exit(1)
    if TITLE is None:
        print("[-] Invalid TITLE")
        exit(1)
    if VERSION is None:
        print("[-] Invalid VERSION")
        exit(1)
    if BRANCH is None:
        print("[-] Invalid BRANCH")
        exit(1)
    if MESSAGE_THREAD_ID and MESSAGE_THREAD_ID != "":
        try:
            MESSAGE_THREAD_ID = int(MESSAGE_THREAD_ID)
        except:
            print("[-] Invalid MESSAGE_THREAD_ID")
            exit(1)
    else:
        MESSAGE_THREAD_ID = None
    if DEVELOPING_THREAD_ID and DEVELOPING_THREAD_ID != "":
        try:
            DEVELOPING_THREAD_ID = int(DEVELOPING_THREAD_ID)
        except:
            print("[-] Invalid DEVELOPING_THREAD_ID")
            exit(1)
    else:
        DEVELOPING_THREAD_ID = None
        
async def send_rich_message(bot: AsyncTeleBot, chat_id: int, rich_message: InputRichMessage, message_thread_id=None):
    try:
        await asyncio.sleep(random.uniform(0.2, 0.8))
        message = await bot.send_rich_message(chat_id=chat_id, rich_message=rich_message, message_thread_id=message_thread_id)
        print(f"[DEBUG] Telegram response: message_id={message.message_id}")
        print("[DEBUG] Returned rich_message (server response, including document thumbnails):")
        print(json.dumps(message.json.get('rich_message'), ensure_ascii=False))
        return message
    except ApiTelegramException as e:
        if e.error_code != 429:
            raise
        retry_after = e.result_json['parameters']['retry_after']
        print(f"[-] Hit Telegram flood limit, retrying after {retry_after} seconds...")
        await asyncio.sleep(retry_after)
        return await send_rich_message(bot, chat_id, rich_message, message_thread_id)

def summarize_received_document_thumbnails(lines, filenames):
    # Only inspect incoming MTProto updates; never echo tokens, IDs or message text.
    entries = []
    incoming = False
    entry = []
    for line in lines:
        if re.match(r'^\[\s*\d+\]', line):
            if entry:
                entries.append(''.join(entry))
            incoming = 'UpdatesManager.cpp:' in line and 'Receive ' in line
            entry = []
        if incoming:
            entry.append(line)
    if entry:
        entries.append(''.join(entry))

    summaries = []
    for entry in entries:
        for document in re.finditer(r'(?m)^( *)(?:document = )?document \{\n(.*?)^\1\}', entry, re.S):
            indent, body = document.groups()
            filename = re.search(r'^ *file_name = "([^\n]*)"$', body, re.M)
            if filename is None or filename[1] not in filenames:
                continue
            thumbs = re.search(r'^' + indent + r'  thumbs = vector\[(\d+)\] \{\n(.*?)^'
                               + indent + r'  \}', body, re.M | re.S)
            flags_match = re.search(r'^' + indent + r'  flags = (-?\d+)$', body, re.M)
            flags = int(flags_match[1]) if flags_match else None
            has_thumbs = bool(flags & 1) if flags is not None else None
            summaries.append({
                'file_name': filename[1],
                'flags': flags,
                'thumbs_flag': has_thumbs,
                'thumbs_count': int(thumbs[1]) if thumbs else (0 if has_thumbs is False else None),
                'thumb_sizes': [int(value) for value in re.findall(r'^ *[wh] = (\d+)$', thumbs[2], re.M)]
                               if thumbs else [],
            })
    return summaries


def print_thumbnail_upload_log():
    # Never publish the raw TDLib log: it contains tokens and unrelated chat data.
    counts = {'upload_requested': 0, 'uploaded_input_file': 0, 'upload_returned_null': 0,
              'mtproto_document_with_thumb': 0, 'mtproto_document_without_thumb': 0}
    pending_document = False
    with open(bot_api_log, encoding='utf-8', errors='replace') as log:
        for line in log:
            if 'Ask to upload thumbnail ' in line:
                counts['upload_requested'] += 1
            if 'has been uploaded as ' in line and 'Thumbnail ' in line:
                if 'has been uploaded as null' in line:
                    counts['upload_returned_null'] += 1
                elif 'has been uploaded as inputFile' in line:
                    counts['uploaded_input_file'] += 1
            if 'inputMediaUploadedDocument {' in line:
                pending_document = True
            elif pending_document and 'thumb = ' in line:
                key = 'mtproto_document_without_thumb' if 'thumb = null' in line else 'mtproto_document_with_thumb'
                counts[key] += 1
                pending_document = False
            for marker in ('Ignore thumbnail file: ', 'Failed to '):
                if (marker in line and 'thumbnail' in line.lower()
                        and ('PhotoSize.cpp:' in line or 'FileManager.cpp:' in line)):
                    detail = line[line.index(marker):].strip()
                    for secret in (BOT_TOKEN, API_HASH):
                        detail = detail.replace(secret, '<redacted>')
                    print(f'[DEBUG] TDLib thumbnail error: {detail}')
                    break
    print('[DEBUG] TDLib thumbnail trace counts (entire run, not per message): ' + json.dumps(counts))
    filenames = {Path(file).name for file in sys.argv[1:]}
    with open(bot_api_log, encoding='utf-8', errors='replace') as log:
        received = summarize_received_document_thumbnails(log, filenames)
    print(f'[DEBUG] Incoming MTProto APK document observations: {len(received)} (may include repeats)')
    for document in received:
        print('[DEBUG] Incoming MTProto document thumbs: ' + json.dumps(document, ensure_ascii=False))
    if not received:
        print('[DEBUG] No matching incoming document captured; raw thumbs status remains unknown')


async def test_document_thumbnail(apk_path):
    # Temporary direct HTTP comparison; bypass pyTelegramBotAPI's media conversion.
    import aiohttp
    import subprocess
    from contextlib import ExitStack
    from importlib.metadata import version

    assets = Path(__file__).resolve().parents[1] / '.github' / 'assets'
    wear = detect_ui_from_filename(apk_path) == 'Wear OS'
    thumbnail = assets / ('manager-wear-release.jpg' if wear else 'manager-release.jpg')
    apk = Path(apk_path).resolve()
    print(f"[DEBUG] pyTelegramBotAPI version: {version('pyTelegramBotAPI')}")
    binary_version = subprocess.run(['./telegram-bot-api-binary', '--version'],
                                    capture_output=True, text=True, check=True)
    print(f"[DEBUG] Bot API binary version: {binary_version.stdout.strip()} {binary_version.stderr.strip()}")
    # Ubuntu runners provide `file`; it reports JPEG encoding and pixel dimensions.
    image_info = subprocess.check_output(['file', '--brief', str(thumbnail)], text=True).strip()
    print(f"[DEBUG] Thumbnail: {thumbnail.name}; bytes={thumbnail.stat().st_size}; {image_info}")

    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=350)) as session:
        for upload_apk in (False, True):
            mode = 'multipart-apk-and-jpeg' if upload_apk else 'local-apk-multipart-jpeg'
            while True:
                # Reopen every part on retries: aiohttp consumes and closes streams.
                with ExitStack() as stack:
                    form = aiohttp.FormData()
                    form.add_field('chat_id', str(CHAT_ID))
                    if MESSAGE_THREAD_ID is not None:
                        form.add_field('message_thread_id', str(MESSAGE_THREAD_ID))
                    form.add_field('caption', f'缩略图对照测试 / Thumbnail comparison: {mode}')
                    form.add_field('thumbnail', 'attach://thumb')
                    form.add_field('thumb', stack.enter_context(thumbnail.open('rb')),
                                   filename=thumbnail.name, content_type='image/jpeg')
                    if upload_apk:
                        form.add_field('document', stack.enter_context(apk.open('rb')),
                                       filename=apk.name, content_type='application/octet-stream')
                    else:
                        form.add_field('document', apk.as_uri())
                    print(f"[DEBUG] Direct sendDocument: mode={mode}; apk={apk.name}; "
                          f"apk_bytes={apk.stat().st_size}; thumbnail=attach://thumb; "
                          "JPEG file part=thumb (image/jpeg); using CI chat/topic")
                    async with session.post(f'{BOT_API_BASE_URL}/bot{BOT_TOKEN}/sendDocument', data=form) as response:
                        result = await response.json()
                        status = response.status
                if result.get('ok'):
                    message = result['result']
                    print(f"[DEBUG] Direct sendDocument response: mode={mode}; message_id={message['message_id']}")
                    print(json.dumps(message['document'], ensure_ascii=False))
                    if message['document'].get('thumbnail'):
                        print('[DEBUG] Thumbnail returned; stopping comparison')
                        return
                    print(f'[DEBUG] No thumbnail returned for {mode}')
                    break
                if result.get('error_code') == 429:
                    retry_after = result['parameters']['retry_after']
                    print(f'[-] Direct sendDocument flood limit; retrying after {retry_after} seconds')
                    await asyncio.sleep(retry_after)
                    continue
                raise RuntimeError(f"Direct sendDocument failed: HTTP {status}; "
                                   f"error_code={result.get('error_code')}; {result.get('description')}")


async def main():
    print("[+] Uploading to telegram")
    check_environ()
    await wait_for_bot_api()
    files = sys.argv[1:]
    print("[+] Files:", files)
    if len(files) <= 0:
        print("[-] No files to upload")
        exit(1)
    print("[+] Logging in Telegram with bot")
    bot = AsyncTeleBot(BOT_TOKEN)
    rich_message = get_rich_message()
    rich_message.blocks = get_release_document_blocks(files) + rich_message.blocks
    print("[+] Rich message: ")
    print("---")
    print(rich_message.to_json())
    print("---")
    print("[+] Sending")
    await send_rich_message(bot=bot, chat_id=CHAT_ID, rich_message=rich_message, message_thread_id=MESSAGE_THREAD_ID)
    if TITLE.lower() == "manager" and (BRANCH == "main" or GITHUB_REF_TYPE == "tag"):
        print("[+] Sending main branch updated message")
        await send_rich_message(bot=bot, chat_id=CHAT_ID, rich_message=get_main_updated_message(),
                                message_thread_id=DEVELOPING_THREAD_ID)
    test_apk = next((file for file in files if not Path(file).name.lower().endswith('-debug.apk')), None)
    if test_apk is not None:
        print("[DEBUG] Testing direct sendDocument multipart thumbnails (at most two successful sends)")
        await test_document_thumbnail(test_apk)
    print("[+] Done!")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"[-] An error occurred: {e}")
    finally:
        try:
            process.kill()
            process.wait()
            print_thumbnail_upload_log()
            os.unlink(bot_api_log)
        except:
            pass
