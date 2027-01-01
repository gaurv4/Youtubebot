import os
import requests
import json

class BotCommands:
  Authorize = ['auth', 'authorize']
  Update = ['update', 'up']
  Restart = ['restart']
  Log = ['log']

class Messages:

    START_MSG = (
        "<b>Welcome, {}!</b>\n\n"
        "I can upload Telegram videos to your YouTube channel, download supported non-DRM HLS streams to Telegram, "
        "and apply a custom thumbnail and embedded subtitle tracks during YouTube uploads.\n\n"
        "Use /login to connect YouTube, /help for instructions, and /m3u8 with a public HLS playlist URL."
    )

    HELP_MSG = [
        ".",
        "Hi there.\n\nFirst things first. You should be aware that youtube processes each and every video uploaded, "
        "and its AI is amazing that it flags the video for copyrights if it finds copywrited content as soon as its "
        "uploaded, and you will not be able to publish the video.\n\nRead through all the pages to know how I work.",
        "**Lets learn how I work.**\n\n**Step 1:** __You authorise me to upload to your youtube channel.More about "
        "this in comming pages.__\n\n**Step 2:** __You forward any Telegram video to me.__\n\n**Step 3:** __You reply "
        "__/upload __to the forwarded video file.You can also specify some title in the upload command, but its "
        "optional though.Title will follow the __`/upload`.__If no title is given, filename will be used as title.__"
        "\n\n**Step 4:** __I remotely download the file and uploads to your Youtube channel.__\n\n**Step 5:** __I "
        "send you the YouTube link after upload.__\n\nUse /thumbnail replying to an image to attach a custom thumbnail to the next upload. Use /history to view uploads. Use /accounts and /useaccount to manage channels. /m3u8 URL downloads a public non-DRM HLS stream to Telegram.",
        "**Create your youtube channel**\n\nThere is no point in using me if you dont have a Youtube Channel.So go "
        "through the given steps to create one.\n\n**Step 1:** __Sign in to YouTube on a computer or using the mobile."
        "__\n\n**Step 2:** __Try any action that requires a channel, such as uploading a video, posting a comment, "
        "or creating a playlist.__\n\n**Step 3:** __If you don't yet have a channel, you'll see a prompt to create "
        "a channel.__\n\n**Step 4:** __Check the details and confirm to create your new channel.__",
        "**Verify your YouTube account**\n\nYoutube take spam and abuse very seriously. So you are asked to verify "
        "your Youtube account. Once you've verified your account, you will be able to upload videos longer than 15 "
        "minutes. If you haven't verified your account every video uploaded which are longer than 15 minutes will be "
        "removed.\n[Verify your Youtube account here.](http://www.youtube.com/verify)\n\n__Remember to verify your "
        "project, else your uploads will be kept private.__",
        "**Connect your YouTube account.**\n\nUse `/login` and open the Google authorization button. Sign in and approve the YouTube upload permission. "
        "Google redirects back automatically; you do not need to copy or send an authorization code. "
        "Your OAuth credentials are encrypted and saved in MongoDB so they survive normal Render restarts. "
        "Use `/logout` to remove the saved connection.\n\n**Permissions:** the bot requests YouTube access to upload videos, captions and thumbnails.\n\n"
        "The bot uses this scope to upload videos, embedded subtitle tracks and custom thumbnails to your channel.",
    ]

    LOGIN_MSG = "Use /login and complete Google authorization in your browser. The callback is automatic; credentials are encrypted in MongoDB."

    UPDATE_MSG = [
        ".",
        f"**         Date:18-11-2023; Saturday \n\n__• Added /log Command.\n• Added /status Command.\n• Added /restart Command.\n• Added /users Command.\n• Added Database Support.__**",
        f"**         Date:03-05-2023; Wednesday \n\n__• Created Upgrade Option.\n• Fixed some minor bugs.__**",
        f"**         Date:06-12-2022; Tuesday \n\n__• Added Render Support and fixes some issues.__**", 
        f"**         Date:04-11-2022; Friday \n\n__• Updated Code to support on Koyeb.com.__**",
        f"**         Date:14-07-2022; Thrusday \n\n__• Added Option for Private Use.__**",
        f"**         Date:06-06-2022; Monday\n\n__• Fixed 400 AUTH_BYTES_INVALID: The authorization bytes are invalid.\n• session_name error in deployment.\n• Unknown error about markdown__.**",  
        f"**Bot owner: {os.environ.get('BOT_OWNER_NAME', 'Bot Owner')}**"
    ]
    UPGRADE_MSG = "**__For Purchase Contact @Kirodewal or Click Below Link---\nhttps://t.me/+97tA4_TrzyowMjk1**"
    
    NOT_A_REPLY_MSG = "Please reply to some video file."

    NOT_A_MEDIA_MSG = "No media file found. " + NOT_A_REPLY_MSG

    NOT_A_VALID_MEDIA_MSG = "This is not a valid media"

    DAILY_QOUTA_REACHED = "Looks like you are trying to upload more than 6 videos today! By default youtube only allows about 6 uploads daily, so this request might fail!!"

    PROCESSING = "Processing....."

    NOT_AUTHENTICATED_MSG = "You have not authenticated me to upload video to any account. see /help to authenticate"

    NO_AUTH_CODE_MSG = "There is no code. Please provide some code"

    AUTH_SUCCESS_MSG = "Congrats, you have successfully authenticated me to upload to Youtube.\nHappy uploading!"

    AUTH_FAILED_MSG = "Authentication failed\nDetails:{}"

    AUTH_DATA_SAVE_SUCCESS = "Successfully saved the given auth data!"
