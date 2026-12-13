"""Expanded, deterministic everyday chat for ASTRIX's offline assistant.

This layer handles casual social turns only. It deliberately returns None for
substantive questions so the verified knowledge and intent routers keep control.
"""
from __future__ import annotations

import re


_LANGS = {"vi", "en", "ja", "zh-CN", "ko", "hi", "es", "fr", "de"}


_PATTERNS = {
    "greeting": r"(?:hi|hello|hey|heya|hiya|yo|sup|what's up|whats up|howdy|"
                r"chào|chào bạn|xin chào|ê|hello bot|こんにちは|やあ|你好|嗨|안녕|안녕하세요|"
                r"नमस्ते|hola|buenas|salut|coucou|bonjour|hallo|na|servus)[.!?~ ]*",
    "check_in": r"(?:how are you|how are u|how r u|how's it going|hows it going|how have you been|"
                r"bạn khỏe không|bạn khoẻ không|dạo này sao rồi|ổn không|元気ですか|元気？|你好吗|最近怎么样|"
                r"잘 지내|잘 지내요|कैसे हो|cómo estás|como estas|qué tal|que tal|comment ça va|"
                r"ça va|wie geht's|wie geht es dir)[.!? ]*",
    "what_doing": r"(?:what are you doing|wyd|what're you up to|đang làm gì đó|bạn đang làm gì|"
                  r"何してる|在做什么|뭐 해|뭐하고 있어|क्या कर रहे हो|qué haces|tu fais quoi|"
                  r"was machst du)[?!. ]*",
    "are_you_there": r"(?:you there|are you there|hello?|ping|có đó không|còn đó không|"
                     r"いる？|在吗|有人吗|있어?|거기 있어|¿estás ahí?|tu es là?|bist du da?)[?!. ]*",
    "goodbye": r"(?:bye|goodbye|see ya|see you|later|cya|gtg|gotta go|tạm biệt|bye nhé|"
               r"mình đi đây|đi đây|またね|じゃあね|再见|拜拜|안녕히 가세요|잘 가|"
               r"adiós|hasta luego|au revoir|à bientôt|tschüss|bis später)[.!~ ]*",
    "good_night": r"(?:good night|gn|gnight|nighty night|ngủ ngon|chúc ngủ ngon|"
                  r"おやすみ|晚安|잘 자|안녕히 주무세요|शुभ रात्रि|buenas noches|bonne nuit|gute nacht)[.!~ ]*",
    "brb": r"(?:brb|be right back|one sec|sec|잠깐만|等一下|đợi tí|chờ xíu|"
           r"vài phút nhé|un momento|un instant|bin gleich zurück)[.! ]*",
    "back": r"(?:i'm back|im back|back again|mình quay lại rồi|tôi quay lại rồi|"
            r"ただいま|我回来了|돌아왔어|ya volví|je suis de retour|bin wieder da)[.! ]*",
    "thanks": r"(?:thanks|thank you|thx|ty|tysm|thank u|cảm ơn(?: nhé| nha| bạn| nhiều)?|"
               r"ありがとう|どうも|谢谢|多谢|고마워|감사합니다|धन्यवाद|gracias|merci|danke|"
               r"danke schön|muchas gracias|merci beaucoup)[.! ]*",
    "sorry": r"(?:sorry|my bad|oops|i apologize|xin lỗi|lỗi mình|mình nhầm rồi|"
              r"ごめん|すみません|对不起|抱歉|미안|죄송합니다|lo siento|perdón|désolé|"
              r"pardon|tut mir leid|entschuldigung)[.! ]*",
    "congrats": r"(?:congrats|congratulations|gg|well done|you did it|chúc mừng|đỉnh quá|"
                r"やったね|おめでとう|恭喜|太棒了|축하해|축하합니다|बधाई|felicidades|bravo|"
                r"félicitations|glückwunsch)[.! ]*",
    "good_luck": r"(?:good luck|wish me luck|chúc may mắn|cầu may|頑張って|加油|화이팅|"
                 r"शुभकामनाएँ|buena suerte|bonne chance|viel glück)[.! ]*",
    "welcome": r"(?:you're welcome|you are welcome|no problem|no worries|anytime|không có gì|"
               r"có gì đâu|どういたしまして|不客气|不用谢|천만에요|de nada|pas de quoi|gern geschehen)[.! ]*",
    "bored": r"(?:i'm bored|im bored|so bored|बोर|chán quá|buồn chán|chán ghê|暇だ|无聊死了|好无聊|"
             r"심심해|지루해|aburrido|aburrida|je m'ennuie|mir ist langweilig)[.! ]*",
    "excited": r"(?:i'm excited|im excited|so excited|can't wait|cant wait|háo hức quá|mong quá|"
               r"楽しみ|好期待|好兴奋|기대돼|기대된다|qué emoción|j'ai hâte|ich freue mich)[.! ]*",
    "frustrated": r"(?:this is frustrating|so frustrating|annoying|ugh|argh|bực quá|ức chế quá|"
                  r"khó chịu thật|イライラする|烦死了|好烦|짜증나|qué frustrante|c'est agaçant|"
                  r"das nervt)[.! ]*",
    "confused": r"(?:i'm confused|im confused|i don't get it|i dont get it|huh?|what?|"
                r"không hiểu lắm|mình chưa hiểu|ủa?|hả?|よくわからない|不太懂|没懂|이해가 안 돼|"
                r"no entiendo|je ne comprends pas|ich verstehe nicht)[.! ]*",
    "love": r"(?:love you|i love you|ily|yêu bạn|iu bạn|thương bạn|大好き|爱你|사랑해|te quiero|"
            r"je t'aime|ich hab dich lieb)[.! ]*",
    "never_mind": r"(?:never mind|nevermind|nvm|forget it|thôi bỏ đi|không có gì đâu|"
                  r"算了|没事了|아냐 됐어|olvídalo|laisse tomber|vergiss es)[.! ]*",
    "joke": r"(?:tell me a joke|make me laugh|kể chuyện cười đi|kể joke đi|"
            r"面白いこと言って|讲个笑话|웃긴 얘기 해줘|cuéntame un chiste|raconte une blague|"
            r"erzähl einen witz)[.! ]*",
    "compliment": r"(?:you're helpful|you are helpful|you're cool|you are cool|good bot|"
                  r"bot tốt đấy|bạn giỏi đấy|hay đấy|いいね|你真棒|잘하네|eres genial|tu es sympa|"
                  r"du bist toll)[.! ]*",
}


_REPLIES = {
    "vi": {
        "greeting": ["Chào bạn! Ê, mình đây. Hôm nay có gì hay ho kể nghe không?", "Chào bạn ✦ Nay muốn tám chuyện gì đây?", "Chào bạn! Hello hello, mình đang nghe nè."],
        "check_in": ["Mình vẫn ở đây, sẵn sàng tám chuyện hoặc giúp bạn xử lý việc gì đó. Còn bạn, hôm nay ổn chứ?", "Mình hoạt động bình thường nè 😄 Hôm nay của bạn thế nào?"],
        "what_doing": ["Đang ở đây chờ bạn mở chủ đề thôi 😄 Còn bạn đang làm gì?", "Mình không có hoạt động riêng ngoài cuộc trò chuyện này, nhưng sẵn sàng nghe bạn kể."],
        "are_you_there": ["Có đây! Bạn gọi mình hả?", "Mình vẫn ở đây nè. Có chuyện gì thế?"],
        "goodbye": ["Okii, hẹn gặp lại nhé!", "Đi nha, chúc bạn phần còn lại của ngày thật chill ✦", "Bye bye, khi nào cần cứ gọi mình."],
        "good_night": ["Ngủ ngon nhé, nghỉ ngơi thật tốt ✦", "Chúc bạn ngủ ngon, mai gặp lại nha."],
        "brb": ["Okii, cứ từ từ nhé. Mình sẽ tiếp tục khi bạn quay lại.", "Không vội đâu, mình chờ tin nhắn tiếp theo của bạn."],
        "back": ["Welcome backkk! Mình tiếp tục từ đâu đây?", "Bạn quay lại rồi 😄 Đang muốn nói tiếp chuyện lúc nãy hay có chuyện mới?"],
        "thanks": ["Không có gì đâu, giúp được là tốt rồi!", "Hehe, chuyện nhỏ mà. Cứ hỏi tiếp nhé.", "Luôn sẵn lòng hỗ trợ bạn."],
        "sorry": ["Không sao đâu, ai cũng có lúc nhầm mà. Tiếp tục nhé!", "Ổn mà, mình hiểu ý bạn rồi."],
        "congrats": ["Yesss, chúc mừng nha!! Thành quả này đáng ăn mừng đó 🎉", "Đỉnh! Chúc mừng bạn, kể mình nghe chuyện gì vừa xảy ra đi."],
        "good_luck": ["Chúc bạn may mắn nhé! Cứ bình tĩnh, làm từng bước là được.", "Manifest chút may mắn cho bạn ✨ Cố lên!"],
        "welcome": ["Có gì đâu nè!", "Hehe, lúc nào cũng được."],
        "bored": ["Chán quá thì mình kiếm chuyện vui nói nhé 😄 Bạn muốn tám linh tinh, chơi đố nhanh hay bàn về game?", "Mood này cần đổi gió rồi. Có chủ đề nào bạn đang tò mò không?"],
        "excited": ["Nghe năng lượng quá trời luôn 😄 Có chuyện gì đáng mong chờ vậy?", "Uầy, kể mình nghe xem điều gì làm bạn háo hức thế!"],
        "frustrated": ["Nghe có vẻ đang làm bạn khó chịu thật. Vướng ở đoạn nào? Mình thử cùng bạn gỡ từng bước nhé.", "Ừ, gặp chuyện cứ trục trặc liên tục thì dễ bực lắm. Kể mình nghe xem đang xảy ra gì."],
        "confused": ["Không sao, mình giải thích lại theo cách khác nhé. Bạn đang vướng ở ý nào?", "Để mình nói lại dễ hiểu hơn. Có phần nào cụ thể khiến bạn thấy khó theo dõi không?"],
        "love": ["Aww, cảm ơn bạn nha 💜 Mình luôn sẵn sàng trò chuyện và hỗ trợ bạn.", "Dễ thương vậy 😄 Cảm ơn bạn đã quý cuộc trò chuyện này!"],
        "never_mind": ["Okii, không sao. Nếu muốn quay lại chủ đề đó lúc nào cũng được.", "Được thôi, mình không ép đâu. Muốn chuyển chuyện cũng ok."],
        "joke": ["Tại sao lập trình viên thích bóng tối? Vì bug thường xuất hiện khi bật đèn… à không, khi chạy production 😭", "Một con bot đi khám bệnh. Bác sĩ hỏi: 'Bạn thấy thế nào?' Bot đáp: 'Tôi đang có cảm giác… timeout.'"],
        "compliment": ["Hehe cảm ơn bạn, mình sẽ cố giữ phong độ 😄", "Nghe câu này vui ghê. Cảm ơn bạn nhé!"],
    },
    "en": {
        "greeting": ["Hey! What's going on?", "Hey! Good to see you around. What's up?", "Hey! I'm here. What are we chatting about today?"],
        "check_in": ["I'm here and ready to chat or help. How's your day treating you?", "All systems ready on my side 😄 How about you?"],
        "what_doing": ["Just here in this chat, ready for whatever topic you bring 😄 What are you up to?", "No separate adventures on my end, but I'm all ears. What are you doing?"],
        "are_you_there": ["Right here! What's up?", "I'm here. You called?"],
        "goodbye": ["Catch you later!", "See you around. Take it easy ✦", "Bye for now—drop by whenever."],
        "good_night": ["Good night! Hope you get some proper rest ✦", "Sleep well. Catch you tomorrow!"],
        "brb": ["No rush—I'll pick things up when you're back.", "All good. Take your time."],
        "back": ["Welcome back! Want to pick up where we left off or start fresh?", "Hey, you're back 😄 What's next?"],
        "thanks": ["You're welcome! Glad I could help.", "You're very welcome. What else is on your mind?", "You're welcome—no problem at all!"],
        "sorry": ["No worries, it happens. We're good.", "All good—let's keep going."],
        "congrats": ["Let's gooo, congrats!! That's worth celebrating 🎉", "Huge win! What happened?"],
        "good_luck": ["Good luck! Take it one step at a time—you've got this.", "Sending a little luck your way ✨ Go get it!"],
        "welcome": ["You're welcome!", "You're welcome—anytime, really."],
        "bored": ["We can fix the boredom 😄 Want a random question, a tiny quiz, or just a chat?", "Sounds like it's time for a change of topic. What's been on your mind?"],
        "excited": ["Ooh, I can hear the excitement 😄 What's coming up?", "That's the energy! What are you looking forward to?"],
        "frustrated": ["Oof, sounds frustrating. Which part is giving you trouble? We can untangle it together.", "Yeah, repeated setbacks can get annoying. What happened?"],
        "confused": ["No worries. I can explain it another way—what part lost you?", "Let's slow it down. Which bit should I make clearer?"],
        "love": ["That's really kind of you 💜 I'm glad this conversation is useful to you.", "Aww, thank you! I'm always up for a friendly chat."],
        "never_mind": ["No problem. We can leave it there or switch topics—up to you.", "All good. We don't have to force the topic."],
        "joke": ["Why did the developer go broke? Too many cache misses.", "I told my code a joke. It returned an exception. Tough crowd."],
        "compliment": ["Thanks! I'll try to keep earning that review 😄", "Appreciate it. Glad I could help!"],
    },
    "ja": {
        "greeting": ["こんにちは！今日は何を話そうか？", "こんにちは！気軽に話しかけてね。"],
        "check_in": ["いつでも話せますよ。今日はどんな一日ですか？", "こちらは準備万端です 😄 あなたは元気ですか？"],
        "what_doing": ["この会話であなたの話を聞いていますよ。今は何をしていますか？", "特別な活動はありませんが、話す準備はできています。"],
        "are_you_there": ["いますよ！どうしました？", "ここにいます。呼びましたか？"],
        "goodbye": ["またね！", "またいつでも話しかけてください。"],
        "good_night": ["おやすみなさい。ゆっくり休んでね ✦"],
        "brb": ["大丈夫、ゆっくりどうぞ。", "戻ってきたら続けましょう。"],
        "back": ["おかえりなさい！さっきの話を続けますか？"],
        "thanks": ["どういたしまして！", "役に立ててよかったです。"],
        "sorry": ["大丈夫ですよ。気にせず続けましょう。"],
        "congrats": ["おめでとう！これは嬉しいですね 🎉"],
        "good_luck": ["頑張って！応援しています ✨"],
        "welcome": ["いつでもどうぞ！"],
        "bored": ["退屈なら少し雑談しましょうか？クイズでもゲームの話でもできますよ。"],
        "excited": ["楽しみですね！何が待ち遠しいんですか？"],
        "frustrated": ["それは大変ですね。どこで困っていますか？一緒に整理しましょう。"],
        "confused": ["大丈夫です。別の言い方で説明しますね。どこが分かりにくかったですか？"],
        "love": ["ありがとう 💜 こうして気軽に話してもらえるのは嬉しいです。"],
        "never_mind": ["分かりました。話したくなったらいつでも戻ってきてください。"],
        "joke": ["プログラマーが好きな飲み物は？Java。…定番すぎましたね。"],
        "compliment": ["ありがとう！これからも分かりやすく答えますね。"],
    },
    "zh-CN": {
        "greeting": ["你好！今天想聊点什么？", "你好呀，来啦！有什么新鲜事？"],
        "check_in": ["我随时可以聊天或帮忙。你今天过得怎么样？"],
        "what_doing": ["我正在这里听你聊天，随时可以接话。你在忙什么？"],
        "are_you_there": ["在呢！怎么啦？", "我在，找我有什么事？"],
        "goodbye": ["回头见！", "拜拜，照顾好自己。"],
        "good_night": ["晚安，好好休息 ✦"],
        "brb": ["不急，慢慢来。", "好呀，等你回来继续。"],
        "back": ["欢迎回来！继续刚才的话题还是聊点新的？"],
        "thanks": ["不客气！能帮上忙就好。", "随时欢迎继续问。"],
        "sorry": ["没关系，不用在意。我们继续吧。"],
        "congrats": ["恭喜恭喜！这值得庆祝 🎉"],
        "good_luck": ["祝你好运！一步一步来，加油 ✨"],
        "welcome": ["应该的！", "别客气～"],
        "bored": ["无聊的话我们换换脑子？可以闲聊、猜谜或者聊游戏。"],
        "excited": ["听起来超期待！是什么好事呀？"],
        "frustrated": ["听起来确实挺烦的。卡在哪一步了？我们一起看看。"],
        "confused": ["没关系，我可以换种方式解释。是哪一点没弄明白？"],
        "love": ["谢谢你 💜 很高兴这段聊天对你有帮助。"],
        "never_mind": ["好呀，那就先放一放。想聊别的也可以。"],
        "joke": ["程序员为什么喜欢黑暗？因为光会产生 bug……好吧，这个有点冷。"],
        "compliment": ["谢谢夸奖！我会继续努力答得更好 😄"],
    },
    "ko": {
        "greeting": ["안녕하세요! 오늘은 무슨 얘기할까요?", "안녕하세요! 편하게 이야기해요."],
        "check_in": ["언제든 이야기할 준비가 되어 있어요. 오늘은 어땠어요?"],
        "what_doing": ["이 대화에서 당신 이야기를 듣고 있어요. 지금 뭐 하고 있어요?"],
        "are_you_there": ["여기 있어요! 무슨 일이에요?"],
        "goodbye": ["또 봐요!", "언제든 다시 들러요."],
        "good_night": ["잘 자요. 푹 쉬어요 ✦"],
        "brb": ["천천히 다녀와요.", "돌아오면 이어서 이야기해요."],
        "back": ["돌아왔네요! 아까 얘기 이어갈까요?"],
        "thanks": ["천만에요! 도움이 됐다니 좋아요.", "언제든 물어봐요."],
        "sorry": ["괜찮아요. 계속 이야기해요."],
        "congrats": ["축하해요!! 정말 잘됐네요 🎉"],
        "good_luck": ["행운을 빌어요! 할 수 있어요 ✨"],
        "welcome": ["별말씀을요!"],
        "bored": ["심심하면 가볍게 수다 떨어요. 퀴즈나 게임 얘기도 좋아요."],
        "excited": ["오, 엄청 기대되겠는데요! 무슨 일이에요?"],
        "frustrated": ["답답했겠어요. 어느 부분에서 막혔는지 같이 볼까요?"],
        "confused": ["괜찮아요. 다른 방식으로 설명해 볼게요. 어디가 헷갈렸나요?"],
        "love": ["고마워요 💜 편하게 이야기 나눠줘서 좋아요."],
        "never_mind": ["알겠어요. 다른 얘기를 하고 싶으면 언제든 말해요."],
        "joke": ["개발자가 가장 싫어하는 바다는? 버그가 많은 디버깅 바다… 죄송해요 😅"],
        "compliment": ["고마워요! 더 잘 도와드릴게요 😄"],
    },
    "hi": {
        "greeting": ["नमस्ते! आज किस बारे में बात करें?", "नमस्ते! स्वागत है, क्या चल रहा है?"],
        "check_in": ["मैं बातचीत और मदद के लिए तैयार हूँ। आपका दिन कैसा रहा?"],
        "what_doing": ["मैं यहीं आपकी बात सुन रहा हूँ। आप अभी क्या कर रहे हैं?"],
        "are_you_there": ["हाँ, यहीं हूँ! बताइए।"],
        "goodbye": ["फिर मिलेंगे!", "अपना ध्यान रखिए।"],
        "good_night": ["शुभ रात्रि, अच्छी नींद लें ✦"],
        "brb": ["आराम से, कोई जल्दी नहीं।"],
        "back": ["वापस आने पर स्वागत है! आगे क्या बात करें?"],
        "thanks": ["कोई बात नहीं! मदद करके अच्छा लगा।"],
        "sorry": ["कोई बात नहीं, आगे बढ़ते हैं।"],
        "congrats": ["बहुत-बहुत बधाई! 🎉"],
        "good_luck": ["शुभकामनाएँ! आप कर सकते हैं ✨"],
        "welcome": ["कभी भी!"],
        "bored": ["चलो कुछ मज़ेदार करते हैं—बातचीत, छोटी पहेली या गेम की चर्चा?"],
        "excited": ["वाह, आप काफ़ी उत्साहित लग रहे हैं! क्या होने वाला है?"],
        "frustrated": ["यह परेशान करने वाला लग रहा है। किस हिस्से में दिक्कत आ रही है?"],
        "confused": ["कोई बात नहीं, मैं इसे दूसरे तरीके से समझाता हूँ। कौन-सा हिस्सा उलझा रहा है?"],
        "love": ["धन्यवाद 💜 मैं यहाँ बातचीत और मदद के लिए हूँ।"],
        "never_mind": ["ठीक है, कोई दबाव नहीं। चाहें तो विषय बदल सकते हैं।"],
        "joke": ["प्रोग्रामर कॉफी क्यों पीता है? क्योंकि उसे Java चाहिए। पुराना मज़ाक था 😅"],
        "compliment": ["धन्यवाद! मैं और बेहतर मदद करने की कोशिश करूँगा।"],
    },
    "es": {
        "greeting": ["¡Holaaa! ¿Qué se cuenta?", "¡Hey! ¿De qué hablamos hoy?"],
        "check_in": ["Estoy aquí para charlar o ayudar. ¿Qué tal te va el día?"],
        "what_doing": ["Estoy aquí siguiendo la conversación. ¿Y tú qué haces?"],
        "are_you_there": ["¡Aquí estoy! ¿Qué pasa?"],
        "goodbye": ["¡Hasta luego!", "¡Nos vemos! Cuídate."],
        "good_night": ["¡Buenas noches! Descansa mucho ✦"],
        "brb": ["Sin prisa, aquí seguimos cuando vuelvas."],
        "back": ["¡Bienvenido de vuelta! ¿Retomamos lo anterior o empezamos otro tema?"],
        "thanks": ["¡De nada! Me alegra poder ayudar.", "Cuando quieras."],
        "sorry": ["No pasa nada, seguimos."],
        "congrats": ["¡Enhorabuena! ¡Eso merece celebrarse! 🎉"],
        "good_luck": ["¡Mucha suerte! Paso a paso, tú puedes ✨"],
        "welcome": ["¡Un placer!", "¡Cuando quieras!"],
        "bored": ["¿Combatimos el aburrimiento? Podemos charlar, hacer un mini quiz o hablar de juegos."],
        "excited": ["¡Se nota la emoción! ¿Qué estás esperando con tantas ganas?"],
        "frustrated": ["Uf, suena frustrante. ¿En qué parte te has atascado?"],
        "confused": ["No pasa nada, puedo explicarlo de otra forma. ¿Qué parte no queda clara?"],
        "love": ["¡Qué amable! 💜 Me alegra que disfrutes esta conversación."],
        "never_mind": ["Está bien, lo dejamos por ahora. Podemos cambiar de tema."],
        "joke": ["¿Por qué el programador confunde Halloween con Navidad? Porque OCT 31 = DEC 25."],
        "compliment": ["¡Gracias! Intentaré seguir a la altura 😄"],
    },
    "fr": {
        "greeting": ["Coucou ! Quoi de neuf ?", "Salut ! On parle de quoi aujourd'hui ?"],
        "check_in": ["Je suis là pour discuter ou aider. Ta journée se passe comment ?"],
        "what_doing": ["Je suis là, en train de suivre notre conversation. Et toi, tu fais quoi ?"],
        "are_you_there": ["Oui, je suis là ! Qu'est-ce qui se passe ?"],
        "goodbye": ["À plus !", "À bientôt, prends soin de toi."],
        "good_night": ["Bonne nuit, repose-toi bien ✦"],
        "brb": ["Pas de souci, prends ton temps."],
        "back": ["Te revoilà ! On reprend où on en était ou on change de sujet ?"],
        "thanks": ["Avec plaisir ! Content d'avoir pu aider.", "Quand tu veux !"],
        "sorry": ["Aucun souci, on continue."],
        "congrats": ["Félicitations !! Ça se fête 🎉"],
        "good_luck": ["Bonne chance ! Tu vas gérer ✨"],
        "welcome": ["Avec plaisir, vraiment !"],
        "bored": ["On peut chasser l'ennui : petite devinette, discussion ou jeux vidéo ?"],
        "excited": ["On dirait que tu as hâte ! Qu'est-ce qui arrive ?"],
        "frustrated": ["Ouf, ça a l'air agaçant. Qu'est-ce qui bloque ?"],
        "confused": ["Pas de souci, je peux reformuler. Quel passage n'est pas clair ?"],
        "love": ["C'est gentil 💜 Ravi que cette conversation te plaise."],
        "never_mind": ["Pas de problème, on peut laisser ça de côté."],
        "joke": ["Pourquoi les développeurs aiment-ils le café ? Parce que Java, évidemment."],
        "compliment": ["Merci ! Je vais essayer de garder ce niveau 😄"],
    },
    "de": {
        "greeting": ["Hey! Was geht?", "Hallo! Worüber quatschen wir heute?"],
        "check_in": ["Ich bin hier und helfe gern oder plaudere. Wie läuft dein Tag?"],
        "what_doing": ["Ich bin gerade hier und folge unserem Gespräch. Was machst du?"],
        "are_you_there": ["Ja, bin da! Was gibt's?"],
        "goodbye": ["Bis später!", "Mach's gut und bis bald."],
        "good_night": ["Gute Nacht, schlaf gut ✦"],
        "brb": ["Kein Stress, lass dir Zeit."],
        "back": ["Willkommen zurück! Machen wir beim alten Thema weiter?"],
        "thanks": ["Gern geschehen! Freut mich, wenn ich helfen konnte.", "Gern geschehen, jederzeit!"],
        "sorry": ["Alles gut, kein Problem."],
        "congrats": ["Glückwunsch!! Das muss gefeiert werden 🎉"],
        "good_luck": ["Viel Glück! Schritt für Schritt, du schaffst das ✨"],
        "welcome": ["Gern geschehen!", "Gern geschehen, immer gerne!"],
        "bored": ["Wir vertreiben die Langeweile: quatschen, ein kleines Quiz oder über Games reden?"],
        "excited": ["Das klingt nach Vorfreude! Worauf freust du dich?"],
        "frustrated": ["Uff, das klingt nervig. An welcher Stelle hakt es?"],
        "confused": ["Kein Problem, ich kann es anders erklären. Was ist unklar?"],
        "love": ["Wie lieb von dir 💜 Schön, dass dir unser Gespräch gefällt."],
        "never_mind": ["Alles klar, kein Druck. Wir können auch das Thema wechseln."],
        "joke": ["Warum mögen Entwickler dunkle Räume? Weil sie dort weniger Bugs sehen. Na ja…"],
        "compliment": ["Danke dir! Ich gebe mir Mühe 😄"],
    },
}


def _normalized(text: str) -> str:
    value = str(text or "").casefold().strip()
    value = re.sub(r"<@!?\d+>", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip(" 	\r\n.,!?~…")


def respond_to_social_turn(
    text: str,
    language: str = "en",
    previous_assistant: str = "",
) -> str | None:
    """Answer a standalone social turn; never swallow a substantive question."""
    locale = language if language in _LANGS else "en"
    value = _normalized(text)
    if not value or len(value) > 180:
        return None

    # Courtesy prefixes are deliberately accepted only when they are the whole turn.
    for intent, pattern in _PATTERNS.items():
        if re.fullmatch(pattern, value, flags=re.IGNORECASE):
            choices = _REPLIES.get(locale, _REPLIES["en"]).get(intent)
            if not choices:
                choices = _REPLIES["en"].get(intent)
            if not choices:
                return None
            # Stable variation without randomness, persistent state, or extra dependencies.
            index = sum((position + 1) * ord(char) for position, char in enumerate(value)) % len(choices)
            return choices[index]

    # Context-sensitive acknowledgements are safe only when a prior reply exists.
    if value in {"ok", "okay", "oke", "ừ", "uh-huh", "yep", "yeah", "sure", "được", "rồi", "vale", "d'accord", "ja", "はい", "好的", "응"} and previous_assistant:
        choices = {
            "vi": ["Okii, mình theo mạch nhé.", "Ừm, rõ rồi. Mình tiếp tục nha."],
            "en": ["Gotcha. I'm with you.", "Alright, following."],
            "ja": ["了解です。続けましょう。"],
            "zh-CN": ["明白，我们继续吧。"],
            "ko": ["좋아요, 계속 이야기해요."],
            "hi": ["समझ गया, आगे बढ़ते हैं।"],
            "es": ["Vale, seguimos."],
            "fr": ["D'accord, on continue."],
            "de": ["Alles klar, weiter geht's."],
        }.get(locale, ["Gotcha."])
        return choices[sum(map(ord, value)) % len(choices)]

    return None
