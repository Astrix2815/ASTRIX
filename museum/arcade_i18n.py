"""Complete localization for generated ASTRAL ARCADE puzzle prompts.

Generated identifiers, ciphertext, numeric readings and certificate keywords remain
machine-stable; all explanatory prose and dynamic labels are localized.
"""
import re

_CAUSAL_GRAPH_COPY = {
    "vi": {
        "ASTRAL PARADOX / CAUSAL GRAPH INVESTIGATION": "ASTRAL PARADOX / ĐIỀU TRA ĐỒ THỊ NHÂN QUẢ",
        "DIFFICULTY: IMPOSSIBLE": "CẤP BẤT KHẢ THI",
        "EVENT INDEX:": "DANH MỤC SỰ KIỆN:",
        "DISPUTED CLAIMS:": "CÁC MỆNH ĐỀ CẦN ĐỐI CHIẾU:",
        "TASK: Identify the single claim that reverses the proven causal direction. Do not reconstruct a total timeline: the evidence defines a branching graph, and unrelated events may not have a fixed order. Your first line must state the false claim exactly as: E-XX occurred before E-YY. Explain which verified records form a continuous path that proves the opposite direction, and why the disputed claim is therefore impossible.": "NHIỆM VỤ: Tìm duy nhất mệnh đề đảo ngược chiều nhân quả đã được chứng minh. Không cần dựng một dòng thời gian tuyệt đối: dữ kiện tạo thành đồ thị phân nhánh, nên các sự kiện không liên quan có thể không có thứ tự cố định. Dòng đầu tiên phải ghi chính xác mệnh đề sai theo mẫu: E-XX xảy ra trước E-YY. Hãy giải thích các bản ghi đã xác minh tạo thành đường đi liên tục chứng minh chiều ngược lại và vì sao mệnh đề đang xét không thể đúng.",
        "PROOF FORMAT (required):": "ĐỊNH DẠNG CHỨNG MINH (bắt buộc):",
        "1) First line: E-XX occurred before E-YY": "1) Dòng đầu: E-XX xảy ra trước E-YY",
        "2) Explanation: 80–140 words. Name every intermediate event on your proof path and explain how each adjacent link follows from the archive.": "2) Giải thích: 80–140 tiếng (tách bằng dấu cách). Nêu mọi sự kiện trung gian trên đường chứng minh và giải thích từng liên kết liền kề được suy ra từ dữ liệu lưu trữ như thế nào.",
        "3) Final line: PATH: E-XX > E-XX > ... > E-XX": "3) Dòng cuối: PATH: E-XX > E-XX > ... > E-XX",
        "The PATH starts at the event that is actually earlier and ends at the event that is actually later. Include only the continuous proof path; do not add unrelated events. Each ID must appear once. The explanation and PATH must agree.": "PATH bắt đầu tại sự kiện thực sự xảy ra sớm hơn và kết thúc tại sự kiện thực sự xảy ra muộn hơn. Chỉ ghi đường chứng minh liên tục, không thêm sự kiện không liên quan. Mỗi mã chỉ xuất hiện một lần. Phần giải thích và PATH phải khớp nhau.",
        "No multiple-choice selection is required; submit a written proof.": "Không chọn đáp án trắc nghiệm; hãy nộp bài chứng minh theo định dạng trên."
    },
    "ja": {
        "ASTRAL PARADOX / CAUSAL GRAPH INVESTIGATION": "ASTRAL PARADOX / 因果グラフ調査",
        "DIFFICULTY: IMPOSSIBLE": "難易度：不可能",
        "EVENT INDEX:": "イベント一覧：",
        "DISPUTED CLAIMS:": "検証対象の主張：",
        "TASK: Identify the single claim that reverses the proven causal direction. Do not reconstruct a total timeline: the evidence defines a branching graph, and unrelated events may not have a fixed order. Your first line must state the false claim exactly as: E-XX occurred before E-YY. Explain which verified records form a continuous path that proves the opposite direction, and why the disputed claim is therefore impossible.": "課題：証明済みの因果方向を逆転させている唯一の主張を特定してください。全イベントの時系列を復元する必要はありません。証拠は分岐グラフを形成しており、無関係なイベント間に固定順序はない場合があります。1行目に誤った主張を「E-XX は E-YY より前に発生」と正確に記入してください。反対方向を証明する連続した経路を、どの検証済み記録が構成するのか、なぜ対象の主張が成立しないのかを説明してください。",
        "PROOF FORMAT (required):": "証明形式（必須）：",
        "1) First line: E-XX occurred before E-YY": "1) 1行目：E-XX は E-YY より前に発生",
        "2) Explanation: 80–140 words. Name every intermediate event on your proof path and explain how each adjacent link follows from the archive.": "2) 説明：200～350文字。証明経路上の中間イベントをすべて挙げ、隣接する各リンクが記録からどう導かれるか説明してください。",
        "3) Final line: PATH: E-XX > E-XX > ... > E-XX": "3) 最終行：PATH: E-XX > E-XX > ... > E-XX",
        "The PATH starts at the event that is actually earlier and ends at the event that is actually later. Include only the continuous proof path; do not add unrelated events. Each ID must appear once. The explanation and PATH must agree.": "PATHは実際に早いイベントから実際に遅いイベントへ進みます。連続した証明経路のみを記載し、無関係なイベントを追加しないでください。各IDは1回だけ使用します。説明とPATHを一致させてください。",
        "No multiple-choice selection is required; submit a written proof.": "選択式ではありません。指定形式で証明を提出してください。"
    },
    "zh-CN": {
        "ASTRAL PARADOX / CAUSAL GRAPH INVESTIGATION": "ASTRAL PARADOX / 因果关系图调查",
        "DIFFICULTY: IMPOSSIBLE": "难度：不可能",
        "EVENT INDEX:": "事件索引：",
        "DISPUTED CLAIMS:": "待核验的命题：",
        "TASK: Identify the single claim that reverses the proven causal direction. Do not reconstruct a total timeline: the evidence defines a branching graph, and unrelated events may not have a fixed order. Your first line must state the false claim exactly as: E-XX occurred before E-YY. Explain which verified records form a continuous path that proves the opposite direction, and why the disputed claim is therefore impossible.": "任务：找出唯一一个颠倒了已证实因果方向的命题。无需重建完整时间线：证据构成分支图，无关事件之间可能不存在固定顺序。第一行必须准确写出错误命题：E-XX 发生在 E-YY 之前。说明哪些已验证记录构成连续路径并证明相反方向，以及为什么该命题不可能成立。",
        "PROOF FORMAT (required):": "证明格式（必填）：",
        "1) First line: E-XX occurred before E-YY": "1）第一行：E-XX 发生在 E-YY 之前",
        "2) Explanation: 80–140 words. Name every intermediate event on your proof path and explain how each adjacent link follows from the archive.": "2）解释：240–420字。写出证明路径上的所有中间事件，并说明每一条相邻关系如何由档案记录推出。",
        "3) Final line: PATH: E-XX > E-XX > ... > E-XX": "3）最后一行：PATH: E-XX > E-XX > ... > E-XX",
        "The PATH starts at the event that is actually earlier and ends at the event that is actually later. Include only the continuous proof path; do not add unrelated events. Each ID must appear once. The explanation and PATH must agree.": "PATH 必须从实际较早的事件开始，到实际较晚的事件结束。只填写连续的证明路径，不要加入无关事件。每个编号只能出现一次。解释内容必须与 PATH 一致。",
        "No multiple-choice selection is required; submit a written proof.": "本题不需要选择选项，请按指定格式提交书面证明。"
    },
    "hi": {
        "ASTRAL PARADOX / CAUSAL GRAPH INVESTIGATION": "ASTRAL PARADOX / कारणात्मक ग्राफ़ जाँच",
        "DIFFICULTY: IMPOSSIBLE": "कठिनाई: असंभव",
        "EVENT INDEX:": "घटना सूची:",
        "DISPUTED CLAIMS:": "जाँच के लिए दावे:",
        "TASK: Identify the single claim that reverses the proven causal direction. Do not reconstruct a total timeline: the evidence defines a branching graph, and unrelated events may not have a fixed order. Your first line must state the false claim exactly as: E-XX occurred before E-YY. Explain which verified records form a continuous path that proves the opposite direction, and why the disputed claim is therefore impossible.": "कार्य: उस एकमात्र दावे को पहचानें जो सिद्ध कारणात्मक दिशा को उलटता है। पूरी समयरेखा बनाना आवश्यक नहीं है: साक्ष्य एक शाखित ग्राफ़ बनाते हैं और असंबंधित घटनाओं का निश्चित क्रम नहीं भी हो सकता। पहली पंक्ति में गलत दावा ठीक इस रूप में लिखें: E-XX, E-YY से पहले घटित हुआ। बताएँ कि कौन-से सत्यापित रिकॉर्ड विपरीत दिशा सिद्ध करने वाला सतत मार्ग बनाते हैं और इसलिए विवादित दावा असंभव क्यों है।",
        "PROOF FORMAT (required):": "प्रमाण का प्रारूप (अनिवार्य):",
        "1) First line: E-XX occurred before E-YY": "1) पहली पंक्ति: E-XX, E-YY से पहले घटित हुआ",
        "2) Explanation: 80–140 words. Name every intermediate event on your proof path and explain how each adjacent link follows from the archive.": "2) व्याख्या: 80–140 शब्द। प्रमाण-पथ की हर मध्यवर्ती घटना का नाम दें और समझाएँ कि हर जुड़ा हुआ लिंक अभिलेख से कैसे सिद्ध होता है।",
        "3) Final line: PATH: E-XX > E-XX > ... > E-XX": "3) अंतिम पंक्ति: PATH: E-XX > E-XX > ... > E-XX",
        "The PATH starts at the event that is actually earlier and ends at the event that is actually later. Include only the continuous proof path; do not add unrelated events. Each ID must appear once. The explanation and PATH must agree.": "PATH वास्तविक रूप से पहले हुई घटना से शुरू होकर बाद में हुई घटना पर समाप्त होना चाहिए। केवल सतत प्रमाण-पथ लिखें; असंबंधित घटनाएँ न जोड़ें। प्रत्येक ID केवल एक बार आए। व्याख्या और PATH एक-दूसरे से मेल खाने चाहिए।",
        "No multiple-choice selection is required; submit a written proof.": "यह बहुविकल्पीय प्रश्न नहीं है। निर्धारित प्रारूप में लिखित प्रमाण जमा करें।"
    },
    "ko": {
        "ASTRAL PARADOX / CAUSAL GRAPH INVESTIGATION": "ASTRAL PARADOX / 인과 그래프 조사",
        "DIFFICULTY: IMPOSSIBLE": "난이도: 불가능",
        "EVENT INDEX:": "사건 목록:",
        "DISPUTED CLAIMS:": "검증할 주장:",
        "TASK: Identify the single claim that reverses the proven causal direction. Do not reconstruct a total timeline: the evidence defines a branching graph, and unrelated events may not have a fixed order. Your first line must state the false claim exactly as: E-XX occurred before E-YY. Explain which verified records form a continuous path that proves the opposite direction, and why the disputed claim is therefore impossible.": "과제: 입증된 인과 방향을 뒤집는 단 하나의 주장을 찾으세요. 전체 시간순을 재구성할 필요는 없습니다. 증거는 분기 그래프를 이루며 서로 무관한 사건 사이에는 고정된 순서가 없을 수 있습니다. 첫 줄에는 틀린 주장을 정확히 `E-XX가 E-YY보다 먼저 발생` 형식으로 적으세요. 반대 방향을 입증하는 연속 경로를 어떤 검증 기록이 구성하는지, 해당 주장이 왜 성립할 수 없는지 설명하세요.",
        "PROOF FORMAT (required):": "증명 형식(필수):",
        "1) First line: E-XX occurred before E-YY": "1) 첫 줄: E-XX는 E-YY보다 먼저 발생",
        "2) Explanation: 80–140 words. Name every intermediate event on your proof path and explain how each adjacent link follows from the archive.": "2) 설명: 80~140단어. 증명 경로의 모든 중간 사건을 쓰고 인접한 각 연결이 기록에서 어떻게 도출되는지 설명하세요.",
        "3) Final line: PATH: E-XX > E-XX > ... > E-XX": "3) 마지막 줄: PATH: E-XX > E-XX > ... > E-XX",
        "The PATH starts at the event that is actually earlier and ends at the event that is actually later. Include only the continuous proof path; do not add unrelated events. Each ID must appear once. The explanation and PATH must agree.": "PATH는 실제로 더 이른 사건에서 시작해 실제로 더 늦은 사건에서 끝나야 합니다. 연속된 증명 경로만 적고 무관한 사건은 추가하지 마세요. 각 ID는 한 번만 사용하며 설명과 PATH가 일치해야 합니다.",
        "No multiple-choice selection is required; submit a written proof.": "객관식 선택은 없습니다. 지정된 형식으로 서면 증명을 제출하세요."
    }
}

_PROMPT_COPY = {
    "vi": {
        "TEMPORAL ORDER AUDIT · WRITTEN INVESTIGATION": "KIỂM TRA TRÌNH TỰ THỜI GIAN · ĐIỀU TRA BẰNG LẬP LUẬN",
        "FRACTURE / ENERGY ROUTING": "FRACTURE / ĐIỀU PHỐI NĂNG LƯỢNG",
        "CIPHER WORKBENCH / LAYERED SIGNAL": "BÀN GIẢI MÃ / TÍN HIỆU NHIỀU LỚP",
        "ASTRAL RAID / TACTICAL INCIDENT": "ASTRAL RAID / SỰ CỐ CHIẾN THUẬT",
        "Reconstruct the complete event order and identify the one contradictory relation. First line must be exactly: E-XX occurred before E-YY.": "Hãy tái dựng toàn bộ thứ tự sự kiện và tìm ra quan hệ mâu thuẫn duy nhất. Dòng đầu tiên phải ghi chính xác: E-XX xảy ra trước E-YY.",
        "Then explain the full chain in {minimum}–140 words, naming every intermediate event.": "Sau đó giải thích toàn bộ chuỗi trong {minimum}–140 tiếng (tách bằng dấu cách) và nêu tên mọi sự kiện trung gian.",
        "On a separate line, copy this exact certificate format: PATH: E-XX > E-XX > ... > E-XX.": "Trên một dòng riêng, chép đúng định dạng chứng nhận sau: PATH: E-XX > E-XX > ... > E-XX.",
        "No multiple-choice answers are provided.": "Trò chơi không cung cấp đáp án trắc nghiệm.",
        "Active links:": "Các liên kết đang hoạt động:",
        "Reactor limit:": "Giới hạn lò phản ứng:",
        "units per link.": "đơn vị cho mỗi liên kết.",
        "Boundary rule: a load equal to the reactor limit is safe; only a load strictly greater than the limit is overloaded.": "Quy tắc ngưỡng: tải bằng giới hạn lò phản ứng vẫn an toàn; chỉ tải lớn hơn giới hạn mới bị quá tải.",
        "Inspect every active connection, isolate the only overloaded link, connect all stable links, and align the misdirected crystal node.": "Kiểm tra mọi kết nối, cô lập liên kết duy nhất bị quá tải, nối tất cả liên kết ổn định và căn chỉnh nút tinh thể bị lệch.",
        "First line must be exactly: LINK X IS OVERLOADED. Then explain why its displayed load exceeds the reactor limit and why every other link is safe. You may inspect the crystal controls to validate your diagnosis.": "Dòng đầu tiên phải ghi chính xác: LINK X IS OVERLOADED. Sau đó giải thích vì sao tải hiển thị vượt giới hạn lò phản ứng và vì sao mọi liên kết còn lại đều an toàn. Bạn có thể kiểm tra bộ điều khiển tinh thể để xác nhận kết luận.",
        "Write a {minimum}–140-word proof. On separate lines, add the exact certificates: AUDIT: A=load; B=load; ... (include every link in alphabetical order and replace each load with its displayed number); OVERLOAD: X. The X in the first and last lines must be the same link letter.": "Viết phần chứng minh dài {minimum}–140 tiếng (tách bằng dấu cách). Trên các dòng riêng, thêm đúng hai chứng nhận: AUDIT: A=tải; B=tải; ... (liệt kê mọi liên kết theo thứ tự chữ cái và thay tải bằng con số hiển thị); OVERLOAD: X. Chữ X ở dòng đầu và dòng cuối phải là cùng một mã liên kết.",
        "Ciphertext:": "Bản mã:",
        "Key alignment: begin at position": "Khóa bắt đầu tại vị trí",
        ", then wrap through the key.": ", sau đó tiếp tục tuần hoàn qua khóa.",
        "State the key alignment position in your proof.": "Hãy nêu vị trí bắt đầu của khóa trong phần chứng minh.",
        "Key length:": "Độ dài khóa:",
        "letters.": "chữ cái.",
        "Key clue:": "Manh mối khóa:",
        "Second layer:": "Lớp mã hóa thứ hai:",
        "Caesar shift by": "Dịch Caesar:",
        "Recover the key in Key Lab, reverse the Vigenere layer, then undo the Caesar shift. Submit the exact archive phrase.": "Tìm khóa trong Phòng Thí nghiệm Khóa, đảo ngược lớp Vigenère trước, sau đó hoàn tác phép dịch Caesar. Gửi chính xác cụm từ lưu trữ đã giải mã.",
        "First line must contain only the exact decoded archive phrase. Then write an 80–140-word proof explaining the recovered key, the intermediate text after reversing Vigenere, and the final Caesar reversal. On a separate line, add exactly: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (replace each placeholder with the actual value; no trailing punctuation).": "Dòng đầu tiên chỉ được chứa chính xác cụm từ lưu trữ đã giải mã. Sau đó viết phần chứng minh dài 80–140 tiếng (tách bằng dấu cách), giải thích khóa đã tìm được, văn bản trung gian sau khi đảo ngược Vigenère và bước giải mã Caesar cuối cùng. Trên một dòng riêng, ghi chính xác: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (thay từng chỗ trống bằng giá trị thực tế; không thêm dấu câu ở cuối).",
        "Build a three-turn response plan by applying the doctrine to each telegraphed intent. Coordinate and spend skill energy deliberately.": "Lập kế hoạch phản ứng gồm ba lượt bằng cách áp dụng chiến thuật cho từng hành động đã được báo trước. Phối hợp và sử dụng năng lượng kỹ năng có tính toán. Dùng các nút hành động cho từng lượt; không cần gửi bài tự luận.",
        "Follow the required first-line, proof and certificate format in the prompt.": "Hãy làm theo định dạng dòng đáp án đầu tiên, phần chứng minh và dòng chứng nhận được yêu cầu trong đề bài.",
    },
    "ja": {
        "TEMPORAL ORDER AUDIT · WRITTEN INVESTIGATION": "時系列監査 · 記述式調査",
        "FRACTURE / ENERGY ROUTING": "フラクチャー / エネルギー経路制御",
        "CIPHER WORKBENCH / LAYERED SIGNAL": "暗号解析室 / 多層信号",
        "ASTRAL RAID / TACTICAL INCIDENT": "アストラルレイド / 戦術インシデント",
        "Reconstruct the complete event order and identify the one contradictory relation. First line must be exactly: E-XX occurred before E-YY.": "すべての出来事の順序を復元し、唯一矛盾する関係を特定してください。1行目には正確に「E-XX は E-YY より前に発生」と記入してください。",
        "Then explain the full chain in {minimum}–140 words, naming every intermediate event.": "続けて、中間にあるすべての出来事を挙げながら、全経路を{minimum_chars}～350文字で説明してください。",
        "On a separate line, copy this exact certificate format: PATH: E-XX > E-XX > ... > E-XX.": "別の行に、次の証明形式をそのまま記入してください：PATH: E-XX > E-XX > ... > E-XX。",
        "No multiple-choice answers are provided.": "選択肢はありません。",
        "Active links:": "稼働中のリンク：",
        "Reactor limit:": "リアクター上限：",
        "units per link.": "ユニット / リンク。",
        "Boundary rule: a load equal to the reactor limit is safe; only a load strictly greater than the limit is overloaded.": "境界ルール：負荷がリアクター上限と等しい場合は安全です。上限を厳密に超えた場合のみ過負荷です。",
        "Inspect every active connection, isolate the only overloaded link, connect all stable links, and align the misdirected crystal node.": "すべての接続を調査し、唯一の過負荷リンクを隔離し、安全なリンクを接続して、ずれたクリスタルノードを調整してください。",
        "First line must be exactly: LINK X IS OVERLOADED. Then explain why its displayed load exceeds the reactor limit and why every other link is safe. You may inspect the crystal controls to validate your diagnosis.": "1行目には正確に「LINK X IS OVERLOADED」と記入してください。続けて、表示された負荷がリアクター上限を超える理由と、他のすべてのリンクが安全な理由を説明してください。クリスタル操作を確認して診断を検証できます。",
        "Write a {minimum}–140-word proof. On separate lines, add the exact certificates: AUDIT: A=load; B=load; ... (include every link in alphabetical order and replace each load with its displayed number); OVERLOAD: X. The X in the first and last lines must be the same link letter.": "{minimum_chars}～350文字の証明を書いてください。別々の行に次の証明を追加してください：AUDIT: A=load; B=load; ...（すべてのリンクをアルファベット順に含め、loadを表示された数値に置き換える）；OVERLOAD: X。最初と最後の行のXは同じリンク文字にしてください。",
        "Ciphertext:": "暗号文：",
        "Key alignment: begin at position": "鍵の開始位置：",
        ", then wrap through the key.": "。鍵の末尾まで進んだら先頭に戻ります。",
        "State the key alignment position in your proof.": "証明では鍵の開始位置も明記してください。",
        "Key length:": "鍵の長さ：",
        "letters.": "文字。",
        "Key clue:": "鍵の手掛かり：",
        "Second layer:": "第2層：",
        "Caesar shift by": "シーザーシフト：",
        "Recover the key in Key Lab, reverse the Vigenere layer, then undo the Caesar shift. Submit the exact archive phrase.": "鍵ラボで鍵を特定し、まずヴィジュネル層を逆変換してからシーザーシフトを戻してください。復号した語句を正確に入力してください。",
        "First line must contain only the exact decoded archive phrase. Then write an 80–140-word proof explaining the recovered key, the intermediate text after reversing Vigenere, and the final Caesar reversal. On a separate line, add exactly: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (replace each placeholder with the actual value; no trailing punctuation).": "1行目には復号したアーカイブの語句のみを正確に記入してください。続けて、判明した鍵、ヴィジュネル逆変換後の中間テキスト、最後のシーザー復号を200～350文字で説明してください。別の行に次を正確に記入してください：DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=...（各...を実際の値に置き換え、末尾に句読点を付けないでください）。",
        "Build a three-turn response plan by applying the doctrine to each telegraphed intent. Coordinate and spend skill energy deliberately.": "予告された各行動に戦術を適用し、3ターンの対応計画を立ててください。連携し、スキルエネルギーを計画的に使ってください。各ターンはアクションボタンで操作します。自由記述の回答は不要です。",
        "Follow the required first-line, proof and certificate format in the prompt.": "問題文に示された1行目の回答、証明文、証明コードの形式に従ってください。",
    },
    "zh-CN": {
        "TEMPORAL ORDER AUDIT · WRITTEN INVESTIGATION": "时间顺序审计 · 书面推理调查",
        "FRACTURE / ENERGY ROUTING": "裂变协议 / 能量线路调度",
        "CIPHER WORKBENCH / LAYERED SIGNAL": "密码工作台 / 多层信号",
        "ASTRAL RAID / TACTICAL INCIDENT": "星际突袭 / 战术事件",
        "Reconstruct the complete event order and identify the one contradictory relation. First line must be exactly: E-XX occurred before E-YY.": "重建全部事件的先后顺序，并找出唯一矛盾的关系。第一行必须准确填写：E-XX 发生在 E-YY 之前。",
        "Then explain the full chain in {minimum}–140 words, naming every intermediate event.": "然后用{minimum_chars}–420字解释完整因果链，并写出每一个中间事件。",
        "On a separate line, copy this exact certificate format: PATH: E-XX > E-XX > ... > E-XX.": "另起一行，严格按以下格式填写证明链：PATH: E-XX > E-XX > ... > E-XX。",
        "No multiple-choice answers are provided.": "本题不提供选择题选项。",
        "Active links:": "活动链路：",
        "Reactor limit:": "反应堆上限：",
        "units per link.": "单位/链路。",
        "Boundary rule: a load equal to the reactor limit is safe; only a load strictly greater than the limit is overloaded.": "边界规则：负载等于反应堆上限时仍然安全；只有严格超过上限才算过载。",
        "Inspect every active connection, isolate the only overloaded link, connect all stable links, and align the misdirected crystal node.": "检查所有活动连接，隔离唯一过载链路，连接所有稳定链路，并校准偏移的晶体节点。",
        "First line must be exactly: LINK X IS OVERLOADED. Then explain why its displayed load exceeds the reactor limit and why every other link is safe. You may inspect the crystal controls to validate your diagnosis.": "第一行必须准确填写：LINK X IS OVERLOADED。然后解释显示的负载为何超过反应堆上限，以及其他所有链路为何安全。你可以检查晶体控制装置来验证判断。",
        "Write a {minimum}–140-word proof. On separate lines, add the exact certificates: AUDIT: A=load; B=load; ... (include every link in alphabetical order and replace each load with its displayed number); OVERLOAD: X. The X in the first and last lines must be the same link letter.": "写出{minimum_chars}–420字的证明。另起两行填写以下证明：AUDIT: A=load; B=load; ...（按字母顺序列出每条链路，并将load替换为界面显示的数值）；OVERLOAD: X。首行和末行中的X必须是同一个链路字母。",
        "Ciphertext:": "密文：",
        "Key alignment: begin at position": "密钥起始位置：",
        ", then wrap through the key.": "。到达密钥末尾后从头循环。",
        "State the key alignment position in your proof.": "请在证明中说明密钥的起始位置。",
        "Key length:": "密钥长度：",
        "letters.": "个字母。",
        "Key clue:": "密钥线索：",
        "Second layer:": "第二层：",
        "Caesar shift by": "凯撒位移：",
        "Recover the key in Key Lab, reverse the Vigenere layer, then undo the Caesar shift. Submit the exact archive phrase.": "在密钥实验室找出密钥，先逆转维吉尼亚层，再撤销凯撒位移。准确提交解出的档案短语。",
        "First line must contain only the exact decoded archive phrase. Then write an 80–140-word proof explaining the recovered key, the intermediate text after reversing Vigenere, and the final Caesar reversal. On a separate line, add exactly: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (replace each placeholder with the actual value; no trailing punctuation).": "第一行只能填写准确解出的档案短语。然后用80–140词证明你的解法，说明找到的密钥、逆转维吉尼亚层后的中间文本，以及最后撤销凯撒位移的过程。另起一行严格填写：DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=...（将每个占位符替换为实际值，末尾不要添加标点）。",
        "Build a three-turn response plan by applying the doctrine to each telegraphed intent. Coordinate and spend skill energy deliberately.": "将战术原则应用于每个预告动作，制定三回合应对方案。合理协同并规划技能能量。每回合使用动作按钮操作，无需提交文字论述。",
        "Follow the required first-line, proof and certificate format in the prompt.": "请遵循题目要求的首行答案、证明说明和证明代码格式。",
    },
    "hi": {
        "TEMPORAL ORDER AUDIT · WRITTEN INVESTIGATION": "समय-क्रम जाँच · लिखित विश्लेषण",
        "FRACTURE / ENERGY ROUTING": "फ्रैक्चर / ऊर्जा मार्ग निर्धारण",
        "CIPHER WORKBENCH / LAYERED SIGNAL": "सिफर कार्यशाला / बहु-स्तरीय संकेत",
        "ASTRAL RAID / TACTICAL INCIDENT": "एस्ट्रल रेड / सामरिक घटना",
        "Reconstruct the complete event order and identify the one contradictory relation. First line must be exactly: E-XX occurred before E-YY.": "घटनाओं का पूरा क्रम फिर से बनाएँ और एकमात्र विरोधाभासी संबंध पहचानें। पहली पंक्ति बिल्कुल इस रूप में होनी चाहिए: E-XX, E-YY से पहले घटित हुआ।",
        "Then explain the full chain in {minimum}–140 words, naming every intermediate event.": "इसके बाद हर मध्यवर्ती घटना का नाम लेते हुए पूरी शृंखला को {minimum}–140 शब्दों में समझाएँ।",
        "On a separate line, copy this exact certificate format: PATH: E-XX > E-XX > ... > E-XX.": "अलग पंक्ति में प्रमाण का यही सटीक प्रारूप लिखें: PATH: E-XX > E-XX > ... > E-XX।",
        "No multiple-choice answers are provided.": "इस प्रश्न में बहुविकल्पीय उत्तर नहीं दिए गए हैं।",
        "Active links:": "सक्रिय लिंक:",
        "Reactor limit:": "रिएक्टर सीमा:",
        "units per link.": "इकाई प्रति लिंक।",
        "Boundary rule: a load equal to the reactor limit is safe; only a load strictly greater than the limit is overloaded.": "सीमा नियम: लोड रिएक्टर सीमा के बराबर हो तो सुरक्षित है; केवल सीमा से अधिक लोड ही ओवरलोड है।",
        "Inspect every active connection, isolate the only overloaded link, connect all stable links, and align the misdirected crystal node.": "हर सक्रिय कनेक्शन जाँचें, एकमात्र ओवरलोड लिंक को अलग करें, सभी सुरक्षित लिंक जोड़ें और गलत दिशा वाले क्रिस्टल नोड को संरेखित करें।",
        "First line must be exactly: LINK X IS OVERLOADED. Then explain why its displayed load exceeds the reactor limit and why every other link is safe. You may inspect the crystal controls to validate your diagnosis.": "पहली पंक्ति बिल्कुल यह होनी चाहिए: LINK X IS OVERLOADED। फिर समझाएँ कि उसका दिखाया गया लोड रिएक्टर सीमा से अधिक क्यों है और बाकी सभी लिंक सुरक्षित क्यों हैं।",
        "Write a {minimum}–140-word proof. On separate lines, add the exact certificates: AUDIT: A=load; B=load; ... (include every link in alphabetical order and replace each load with its displayed number); OVERLOAD: X. The X in the first and last lines must be the same link letter.": "{minimum}–140 शब्दों का प्रमाण लिखें। अलग-अलग पंक्तियों में ये सटीक प्रमाण जोड़ें: AUDIT: A=load; B=load; ... (हर लिंक को वर्णक्रम में शामिल करें और load को दिखाए गए अंक से बदलें); OVERLOAD: X। पहली और अंतिम पंक्ति का X एक ही लिंक अक्षर होना चाहिए।",
        "Ciphertext:": "कूटलेख:",
        "Key alignment: begin at position": "कुंजी का आरंभिक स्थान:",
        ", then wrap through the key.": "। कुंजी के अंत पर पहुँचने के बाद फिर शुरुआत से जारी रखें।",
        "State the key alignment position in your proof.": "प्रमाण में कुंजी का आरंभिक स्थान भी बताएँ।",
        "Key length:": "कुंजी की लंबाई:",
        "letters.": "अक्षर।",
        "Key clue:": "कुंजी संकेत:",
        "Second layer:": "दूसरी परत:",
        "Caesar shift by": "सीज़र शिफ्ट:",
        "Recover the key in Key Lab, reverse the Vigenere layer, then undo the Caesar shift. Submit the exact archive phrase.": "Key Lab में कुंजी खोजें, पहले Vigenère परत को उलटें, फिर Caesar शिफ्ट हटाएँ। सटीक डिकोड किया गया संग्रह-वाक्यांश जमा करें।",
        "First line must contain only the exact decoded archive phrase. Then write an 80–140-word proof explaining the recovered key, the intermediate text after reversing Vigenere, and the final Caesar reversal. On a separate line, add exactly: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (replace each placeholder with the actual value; no trailing punctuation).": "पहली पंक्ति में केवल सटीक डिकोड किया गया संग्रह-वाक्यांश लिखें। फिर प्राप्त कुंजी, Vigenère उलटने के बाद के मध्यवर्ती पाठ और अंतिम Caesar उलटाव को समझाते हुए 80–140 शब्दों का प्रमाण दें। अलग पंक्ति में बिल्कुल यह लिखें: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (हर स्थान पर वास्तविक मान भरें; अंत में विराम-चिह्न न लगाएँ)।",
        "Build a three-turn response plan by applying the doctrine to each telegraphed intent. Coordinate and spend skill energy deliberately.": "हर घोषित हमले पर रणनीति लागू करके तीन चरणों की प्रतिक्रिया योजना बनाएँ। समन्वय करें और कौशल ऊर्जा सोच-समझकर खर्च करें। हर चरण के लिए एक्शन बटन इस्तेमाल करें; लिखित उत्तर की आवश्यकता नहीं है।",
        "Follow the required first-line, proof and certificate format in the prompt.": "प्रश्न में बताए गए पहली पंक्ति के उत्तर, प्रमाण और प्रमाण-पंक्ति के प्रारूप का पालन करें।",
    },
    "ko": {
        "TEMPORAL ORDER AUDIT · WRITTEN INVESTIGATION": "시간 순서 감사 · 서면 추론 조사",
        "FRACTURE / ENERGY ROUTING": "프랙처 / 에너지 경로 제어",
        "CIPHER WORKBENCH / LAYERED SIGNAL": "암호 작업대 / 다중 계층 신호",
        "ASTRAL RAID / TACTICAL INCIDENT": "아스트랄 레이드 / 전술 사건",
        "Reconstruct the complete event order and identify the one contradictory relation. First line must be exactly: E-XX occurred before E-YY.": "전체 사건 순서를 재구성하고 유일한 모순 관계를 찾으세요. 첫 번째 줄에는 정확히 다음 형식으로 입력해야 합니다: E-XX가 E-YY보다 먼저 발생했다.",
        "Then explain the full chain in {minimum}–140 words, naming every intermediate event.": "그다음 모든 중간 사건을 언급하며 전체 인과 사슬을 {minimum}~140단어로 설명하세요.",
        "On a separate line, copy this exact certificate format: PATH: E-XX > E-XX > ... > E-XX.": "별도의 줄에 다음 증명 형식을 정확히 입력하세요: PATH: E-XX > E-XX > ... > E-XX.",
        "No multiple-choice answers are provided.": "객관식 선택지는 제공되지 않습니다.",
        "Active links:": "활성 링크:",
        "Reactor limit:": "반응로 한계:",
        "units per link.": "단위/링크.",
        "Boundary rule: a load equal to the reactor limit is safe; only a load strictly greater than the limit is overloaded.": "경계 규칙: 부하가 원자로 한도와 같으면 안전하며, 한도를 엄격히 초과할 때만 과부하입니다.",
        "Inspect every active connection, isolate the only overloaded link, connect all stable links, and align the misdirected crystal node.": "모든 활성 연결을 확인하고 유일한 과부하 링크를 격리한 뒤, 안정된 링크를 연결하고 방향이 어긋난 수정 노드를 정렬하세요.",
        "First line must be exactly: LINK X IS OVERLOADED. Then explain why its displayed load exceeds the reactor limit and why every other link is safe. You may inspect the crystal controls to validate your diagnosis.": "첫 번째 줄에는 정확히 LINK X IS OVERLOADED라고 입력하세요. 이어서 표시된 부하량이 반응로 한계를 초과하는 이유와 다른 모든 링크가 안전한 이유를 설명하세요.",
        "Write a {minimum}–140-word proof. On separate lines, add the exact certificates: AUDIT: A=load; B=load; ... (include every link in alphabetical order and replace each load with its displayed number); OVERLOAD: X. The X in the first and last lines must be the same link letter.": "{minimum}~140단어의 증명을 작성하세요. 별도의 줄에 다음 증명을 정확히 추가하세요: AUDIT: A=load; B=load; ... (모든 링크를 알파벳순으로 포함하고 load를 화면의 실제 수치로 바꾸세요); OVERLOAD: X. 첫 번째와 마지막 줄의 X는 같은 링크 문자여야 합니다.",
        "Ciphertext:": "암호문:",
        "Key alignment: begin at position": "키 시작 위치:",
        ", then wrap through the key.": "입니다. 키 끝에 도달하면 처음부터 반복합니다.",
        "State the key alignment position in your proof.": "증명에 키의 시작 위치도 명시하세요.",
        "Key length:": "키 길이:",
        "letters.": "글자.",
        "Key clue:": "키 단서:",
        "Second layer:": "두 번째 계층:",
        "Caesar shift by": "카이사르 이동:",
        "Recover the key in Key Lab, reverse the Vigenere layer, then undo the Caesar shift. Submit the exact archive phrase.": "키 연구실에서 키를 찾고 비제네르 계층을 먼저 역변환한 다음 카이사르 이동을 되돌리세요. 해독한 보관 문구를 정확히 제출하세요.",
        "First line must contain only the exact decoded archive phrase. Then write an 80–140-word proof explaining the recovered key, the intermediate text after reversing Vigenere, and the final Caesar reversal. On a separate line, add exactly: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (replace each placeholder with the actual value; no trailing punctuation).": "첫 번째 줄에는 정확히 해독한 보관 문구만 입력하세요. 그런 다음 복구한 키, 비제네르 역변환 후의 중간 텍스트, 마지막 카이사르 역변환을 설명하는 80~140단어의 증명을 작성하세요. 별도의 줄에 정확히 입력하세요: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (각 항목을 실제 값으로 바꾸고 끝에 문장부호를 붙이지 마세요).",
        "Build a three-turn response plan by applying the doctrine to each telegraphed intent. Coordinate and spend skill energy deliberately.": "예고된 각 행동에 전술을 적용해 3턴 대응 계획을 세우세요. 협력하고 스킬 에너지를 신중하게 사용하세요. 각 턴은 액션 버튼으로 진행하며 서면 답변은 필요하지 않습니다.",
        "Follow the required first-line, proof and certificate format in the prompt.": "문제에 안내된 첫 번째 답안 줄, 증명문 및 증명 코드 형식을 따르세요.",
    },
}


_EXTRA_PROMPT_COPY = {
 "vi": {
  "Then explain the full chain in {minimum}–140 words, naming every intermediate event.":"Sau đó giải thích toàn bộ chuỗi trong {minimum}–140 tiếng (tách bằng dấu cách) và nêu tên mọi sự kiện trung gian.",
  "the proof must contain 80–140 words (certificate lines do not count). Your PATH line must list every event exactly once in causal order, from the earliest to the latest, using the exact event IDs shown above. Explain why the reversed contradictory relation cannot be true.":"phần chứng minh phải dài 80–140 tiếng (tách bằng dấu cách) (các dòng chứng nhận không được tính). Dòng PATH phải liệt kê mỗi sự kiện đúng một lần theo thứ tự nhân quả, từ sớm nhất đến muộn nhất, sử dụng chính xác mã sự kiện hiển thị phía trên. Hãy giải thích vì sao quan hệ mâu thuẫn bị đảo chiều không thể đúng.",
  "Write a {minimum}–140-word proof citing the exact overloaded load and reactor limit, and explaining why every other link is safe.":"Viết phần chứng minh dài {minimum}–140 tiếng (tách bằng dấu cách), nêu chính xác tải của liên kết quá tải và giới hạn lò phản ứng, đồng thời giải thích vì sao mọi liên kết khác đều an toàn.",
  "On separate lines, add the exact certificates: AUDIT: A=load; B=load; ... (include every link in alphabetical order and replace each load with its displayed number); OVERLOAD: X. The X in the first and last lines must be the same link letter.":"Trên các dòng riêng, thêm đúng các chứng nhận: AUDIT: A=tải; B=tải; ... (liệt kê mọi liên kết theo thứ tự chữ cái và thay tải bằng con số hiển thị); OVERLOAD: X. Chữ X ở dòng đầu và dòng cuối phải là cùng một mã liên kết.",
  "First line must contain only the exact decoded archive phrase. Then write a {minimum}–140-word proof explaining the recovered key, the intermediate text after reversing Vigenere, and the final Caesar reversal.":"Dòng đầu tiên chỉ được chứa chính xác cụm từ lưu trữ đã giải mã. Sau đó viết phần chứng minh dài {minimum}–140 tiếng (tách bằng dấu cách), giải thích khóa đã tìm được, văn bản trung gian sau khi đảo ngược Vigenère và bước giải mã Caesar cuối cùng.",
  "On a separate line, add exactly: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (replace each placeholder with the actual value; no trailing punctuation).":"Trên một dòng riêng, ghi chính xác: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (thay từng chỗ trống bằng giá trị thực tế; không thêm dấu câu ở cuối).",
 },
 "ja": {
  "Then explain the full chain in {minimum}–140 words, naming every intermediate event.":"続けて、中間にあるすべての出来事を挙げながら、全経路を{minimum_chars}～350文字で説明してください。",
  "the proof must contain 80–140 words (certificate lines do not count). Your PATH line must list every event exactly once in causal order, from the earliest to the latest, using the exact event IDs shown above. Explain why the reversed contradictory relation cannot be true.":"証明文は80～140語にしてください（証明コード行は語数に含みません）。PATH行には、表示された正確なイベントIDを使い、最も早い出来事から最も遅い出来事まで、すべてのイベントを因果順に一度ずつ記載してください。逆向きの矛盾した関係が成立しない理由を説明してください。",
  "Write a {minimum}–140-word proof citing the exact overloaded load and reactor limit, and explaining why every other link is safe.":"過負荷リンクの正確な負荷値とリアクター上限を示し、他のすべてのリンクが安全な理由を{minimum_chars}～350文字で証明してください。",
  "On separate lines, add the exact certificates: AUDIT: A=load; B=load; ... (include every link in alphabetical order and replace each load with its displayed number); OVERLOAD: X. The X in the first and last lines must be the same link letter.":"別々の行に次の証明を追加してください：AUDIT: A=load; B=load; ...（すべてのリンクをアルファベット順に記載し、loadを表示された数値に置き換える）；OVERLOAD: X。最初と最後の行のXは同じリンク文字にしてください。",
  "First line must contain only the exact decoded archive phrase. Then write a {minimum}–140-word proof explaining the recovered key, the intermediate text after reversing Vigenere, and the final Caesar reversal.":"1行目には復号したアーカイブの語句のみを正確に記入してください。続けて、判明した鍵、ヴィジュネル逆変換後の中間テキスト、最後のシーザー復号を{minimum_chars}～350文字で説明してください。",
  "On a separate line, add exactly: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (replace each placeholder with the actual value; no trailing punctuation).":"別の行に次を正確に記入してください：DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=...（各...を実際の値に置き換え、末尾に句読点を付けないでください）。",
 },
 "zh-CN": {
  "Then explain the full chain in {minimum}–140 words, naming every intermediate event.":"然后用{minimum_chars}–420字解释完整因果链，并写出每一个中间事件。",
  "the proof must contain 80–140 words (certificate lines do not count). Your PATH line must list every event exactly once in causal order, from the earliest to the latest, using the exact event IDs shown above. Explain why the reversed contradictory relation cannot be true.":"证明正文必须为80–140词（证明代码行不计入词数）。PATH行必须使用上方显示的准确事件编号，按因果顺序从最早到最晚将每个事件恰好列出一次。解释为何反向的矛盾关系不可能成立。",
  "Write a {minimum}–140-word proof citing the exact overloaded load and reactor limit, and explaining why every other link is safe.":"写出{minimum_chars}–420字的证明，列明过载链路的准确负载和反应堆上限，并解释其他所有链路为何安全。",
  "On separate lines, add the exact certificates: AUDIT: A=load; B=load; ... (include every link in alphabetical order and replace each load with its displayed number); OVERLOAD: X. The X in the first and last lines must be the same link letter.":"另起两行填写以下证明：AUDIT: A=load; B=load; ...（按字母顺序列出每条链路，并将load替换为界面显示的数值）；OVERLOAD: X。首行和末行中的X必须是同一个链路字母。",
  "First line must contain only the exact decoded archive phrase. Then write a {minimum}–140-word proof explaining the recovered key, the intermediate text after reversing Vigenere, and the final Caesar reversal.":"第一行只能填写准确解出的档案短语。然后用{minimum_chars}–420字证明你的解法，说明找到的密钥、逆转维吉尼亚层后的中间文本，以及最后撤销凯撒位移的过程。",
  "On a separate line, add exactly: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (replace each placeholder with the actual value; no trailing punctuation).":"另起一行严格填写：DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=...（将每个占位符替换为实际值，末尾不要添加标点）。",
 },
 "hi": {
  "Then explain the full chain in {minimum}–140 words, naming every intermediate event.":"इसके बाद हर मध्यवर्ती घटना का नाम लेते हुए पूरी शृंखला को {minimum}–140 शब्दों में समझाएँ।",
  "the proof must contain 80–140 words (certificate lines do not count). Your PATH line must list every event exactly once in causal order, from the earliest to the latest, using the exact event IDs shown above. Explain why the reversed contradictory relation cannot be true.":"प्रमाण 80–140 शब्दों का होना चाहिए (प्रमाण-पंक्तियाँ शब्द-गणना में शामिल नहीं हैं)। PATH पंक्ति में ऊपर दिए गए सटीक घटना IDs का उपयोग करते हुए सबसे पहले से सबसे बाद तक हर घटना को कारण-क्रम में ठीक एक बार लिखें। समझाएँ कि उलटा विरोधाभासी संबंध सही क्यों नहीं हो सकता।",
  "Write a {minimum}–140-word proof citing the exact overloaded load and reactor limit, and explaining why every other link is safe.":"ओवरलोड लिंक का सटीक लोड और रिएक्टर सीमा बताते हुए {minimum}–140 शब्दों का प्रमाण दें और समझाएँ कि बाकी सभी लिंक सुरक्षित क्यों हैं।",
  "On separate lines, add the exact certificates: AUDIT: A=load; B=load; ... (include every link in alphabetical order and replace each load with its displayed number); OVERLOAD: X. The X in the first and last lines must be the same link letter.":"अलग-अलग पंक्तियों में ये सटीक प्रमाण जोड़ें: AUDIT: A=load; B=load; ... (हर लिंक को वर्णक्रम में शामिल करें और load को दिखाए गए अंक से बदलें); OVERLOAD: X। पहली और अंतिम पंक्ति का X एक ही लिंक अक्षर होना चाहिए।",
  "First line must contain only the exact decoded archive phrase. Then write a {minimum}–140-word proof explaining the recovered key, the intermediate text after reversing Vigenere, and the final Caesar reversal.":"पहली पंक्ति में केवल सटीक डिकोड किया गया संग्रह-वाक्यांश लिखें। फिर प्राप्त कुंजी, Vigenère उलटने के बाद के मध्यवर्ती पाठ और अंतिम Caesar उलटाव को समझाते हुए {minimum}–140 शब्दों का प्रमाण दें।",
  "On a separate line, add exactly: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (replace each placeholder with the actual value; no trailing punctuation).":"अलग पंक्ति में बिल्कुल यह लिखें: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (हर स्थान पर वास्तविक मान भरें; अंत में विराम-चिह्न न लगाएँ)।",
 },
 "ko": {
  "Then explain the full chain in {minimum}–140 words, naming every intermediate event.":"그다음 모든 중간 사건을 언급하며 전체 인과 사슬을 {minimum}~140단어로 설명하세요.",
  "the proof must contain 80–140 words (certificate lines do not count). Your PATH line must list every event exactly once in causal order, from the earliest to the latest, using the exact event IDs shown above. Explain why the reversed contradictory relation cannot be true.":"증명문은 80~140단어여야 합니다(증명 코드 줄은 단어 수에 포함되지 않습니다). PATH 줄에는 위에 표시된 정확한 사건 ID를 사용해 가장 이른 사건부터 가장 늦은 사건까지 모든 사건을 인과 순서대로 한 번씩 나열하세요. 반대 방향의 모순 관계가 성립할 수 없는 이유를 설명하세요.",
  "Write a {minimum}–140-word proof citing the exact overloaded load and reactor limit, and explaining why every other link is safe.":"과부하 링크의 정확한 부하량과 반응로 한계를 제시하고 다른 모든 링크가 안전한 이유를 {minimum}~140단어로 증명하세요.",
  "On separate lines, add the exact certificates: AUDIT: A=load; B=load; ... (include every link in alphabetical order and replace each load with its displayed number); OVERLOAD: X. The X in the first and last lines must be the same link letter.":"별도의 줄에 다음 증명을 정확히 추가하세요: AUDIT: A=load; B=load; ... (모든 링크를 알파벳순으로 포함하고 load를 화면의 실제 수치로 바꾸세요); OVERLOAD: X. 첫 번째와 마지막 줄의 X는 같은 링크 문자여야 합니다.",
  "First line must contain only the exact decoded archive phrase. Then write a {minimum}–140-word proof explaining the recovered key, the intermediate text after reversing Vigenere, and the final Caesar reversal.":"첫 번째 줄에는 정확히 해독한 보관 문구만 입력하세요. 그런 다음 복구한 키, 비제네르 역변환 후의 중간 텍스트, 마지막 카이사르 역변환을 설명하는 {minimum}~140단어의 증명을 작성하세요.",
  "On a separate line, add exactly: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (replace each placeholder with the actual value; no trailing punctuation).":"별도의 줄에 정확히 입력하세요: DECRYPTION: KEY=...; SHIFT=...; KEY_OFFSET=...; INTERMEDIATE=...; PLAINTEXT=... (각 항목을 실제 값으로 바꾸고 끝에 문장부호를 붙이지 마세요).",
 },
}


_DUAL_LIMIT_FRACTURE_COPY = {
    "vi": {
        "FRACTURE / DUAL-LIMIT ENERGY ROUTING": "FRACTURE / ĐIỀU PHỐI NĂNG LƯỢNG HAI NGƯỠNG",
        "Global reactor limit:": "Giới hạn lò phản ứng toàn cục:",
        "units.": "đơn vị.",
        "Each link also displays its own BUS CAP.": "Mỗi liên kết cũng hiển thị GIỚI HẠN BUS riêng.",
        "A link is safe only when its load is at or below both the global reactor limit and its local bus cap; exceeding either limit overloads it.": "Một liên kết chỉ an toàn khi tải không vượt cả giới hạn lò phản ứng toàn cục lẫn giới hạn bus cục bộ; vượt một trong hai giới hạn đều được tính là quá tải.",
        "Boundary rule: equality with either limit is safe; only a strictly greater load violates that limit.": "Quy tắc biên: tải bằng một trong hai giới hạn vẫn an toàn; chỉ khi tải lớn hơn nghiêm ngặt mới vi phạm giới hạn đó.",
        "First line must be exactly: LINK X IS OVERLOADED. Then explain the overloaded link's exact load, global limit and local bus cap, and why every other link satisfies both constraints. You may inspect the crystal controls to validate your diagnosis.": "Dòng đầu phải ghi chính xác: LINK X IS OVERLOADED. Sau đó giải thích tải chính xác của liên kết quá tải, giới hạn toàn cục và bus cap cục bộ, đồng thời nêu vì sao mọi liên kết khác đều thỏa cả hai ràng buộc. Bạn có thể kiểm tra bộ điều khiển tinh thể để xác minh chẩn đoán.",
        "IMPOSSIBLE: On separate lines, add the exact certificates: AUDIT: A=load/buscap; B=load/buscap; ... (include every link in alphabetical order and replace both values with their displayed numbers); OVERLOAD: X. The X in the first and last lines must be the same link letter.": "BẤT KHẢ THI: Trên các dòng riêng, thêm chính xác các chứng nhận: AUDIT: A=tải/buscap; B=tải/buscap; ... (liệt kê mọi liên kết theo thứ tự chữ cái và thay cả hai giá trị bằng số hiển thị); OVERLOAD: X. Chữ X ở dòng đầu và dòng cuối phải là cùng một mã liên kết.",
    },
    "ja": {
        "FRACTURE / DUAL-LIMIT ENERGY ROUTING": "フラクチャー / 二重上限エネルギー経路",
        "Global reactor limit:": "リアクター全体上限：",
        "units.": "ユニット。",
        "Each link also displays its own BUS CAP.": "各リンクには個別のBUS CAPも表示されます。",
        "A link is safe only when its load is at or below both the global reactor limit and its local bus cap; exceeding either limit overloads it.": "リンクは負荷がリアクター全体上限とローカルバス上限の両方以下の場合のみ安全です。どちらか一方でも超えると過負荷になります。",
        "Boundary rule: equality with either limit is safe; only a strictly greater load violates that limit.": "境界ルール：どちらの上限と等しい負荷も安全です。上限を厳密に超えた場合のみ違反となります。",
        "First line must be exactly: LINK X IS OVERLOADED. Then explain the overloaded link's exact load, global limit and local bus cap, and why every other link satisfies both constraints. You may inspect the crystal controls to validate your diagnosis.": "1行目には正確にLINK X IS OVERLOADEDと記入してください。続けて、過負荷リンクの正確な負荷、全体上限、ローカルバス上限、および他のすべてのリンクが両方の条件を満たす理由を説明してください。クリスタル操作を確認して診断を検証できます。",
        "IMPOSSIBLE: On separate lines, add the exact certificates: AUDIT: A=load/buscap; B=load/buscap; ... (include every link in alphabetical order and replace both values with their displayed numbers); OVERLOAD: X. The X in the first and last lines must be the same link letter.": "不可能：別々の行に次の証明を正確に追加してください：AUDIT: A=load/buscap; B=load/buscap; ...（すべてのリンクをアルファベット順に記載し、両方の値を表示された数値に置き換える）；OVERLOAD: X。最初と最後の行のXは同じリンク文字にしてください。",
    },
    "zh-CN": {
        "FRACTURE / DUAL-LIMIT ENERGY ROUTING": "裂变协议 / 双重上限能量调度",
        "Global reactor limit:": "全局反应堆上限：",
        "units.": "单位。",
        "Each link also displays its own BUS CAP.": "每条链路还会显示自己的 BUS CAP（母线容量）。",
        "A link is safe only when its load is at or below both the global reactor limit and its local bus cap; exceeding either limit overloads it.": "只有当链路负载同时不超过全局反应堆上限和本地母线容量时才算安全；超过任一上限都会导致过载。",
        "Boundary rule: equality with either limit is safe; only a strictly greater load violates that limit.": "边界规则：负载等于任一上限时仍然安全；只有严格超过该上限才算违规。",
        "First line must be exactly: LINK X IS OVERLOADED. Then explain the overloaded link's exact load, global limit and local bus cap, and why every other link satisfies both constraints. You may inspect the crystal controls to validate your diagnosis.": "第一行必须准确填写：LINK X IS OVERLOADED。然后说明过载链路的准确负载、全局上限和本地母线容量，并解释其他所有链路为何同时满足两项约束。你可以检查晶体控制装置来验证判断。",
        "IMPOSSIBLE: On separate lines, add the exact certificates: AUDIT: A=load/buscap; B=load/buscap; ... (include every link in alphabetical order and replace both values with their displayed numbers); OVERLOAD: X. The X in the first and last lines must be the same link letter.": "不可能：另起单独的行，准确填写以下证明：AUDIT: A=load/buscap; B=load/buscap; ...（按字母顺序列出每条链路，并将两个值都替换为界面显示的数字）；OVERLOAD: X。首行和末行中的X必须是同一个链路字母。",
    },
    "hi": {
        "FRACTURE / DUAL-LIMIT ENERGY ROUTING": "फ्रैक्चर / दोहरी सीमा ऊर्जा मार्ग निर्धारण",
        "Global reactor limit:": "वैश्विक रिएक्टर सीमा:",
        "units.": "इकाइयाँ।",
        "Each link also displays its own BUS CAP.": "हर लिंक अपना अलग BUS CAP भी दिखाता है।",
        "A link is safe only when its load is at or below both the global reactor limit and its local bus cap; exceeding either limit overloads it.": "लिंक तभी सुरक्षित है जब उसका लोड वैश्विक रिएक्टर सीमा और स्थानीय बस कैप, दोनों से अधिक न हो; इनमें से किसी एक सीमा को पार करने पर लिंक ओवरलोड है।",
        "Boundary rule: equality with either limit is safe; only a strictly greater load violates that limit.": "सीमा नियम: किसी भी सीमा के बराबर लोड सुरक्षित है; केवल उससे अधिक लोड ही उस सीमा का उल्लंघन करता है।",
        "First line must be exactly: LINK X IS OVERLOADED. Then explain the overloaded link's exact load, global limit and local bus cap, and why every other link satisfies both constraints. You may inspect the crystal controls to validate your diagnosis.": "पहली पंक्ति बिल्कुल यह होनी चाहिए: LINK X IS OVERLOADED। फिर ओवरलोड लिंक का सटीक लोड, वैश्विक सीमा और स्थानीय बस कैप बताएँ, और समझाएँ कि बाकी सभी लिंक दोनों शर्तें क्यों पूरी करते हैं। आप अपने निष्कर्ष की जाँच के लिए क्रिस्टल नियंत्रण देख सकते हैं।",
        "IMPOSSIBLE: On separate lines, add the exact certificates: AUDIT: A=load/buscap; B=load/buscap; ... (include every link in alphabetical order and replace both values with their displayed numbers); OVERLOAD: X. The X in the first and last lines must be the same link letter.": "असंभव: अलग-अलग पंक्तियों में ये सटीक प्रमाण जोड़ें: AUDIT: A=load/buscap; B=load/buscap; ... (हर लिंक को वर्णक्रम में शामिल करें और दोनों मानों को दिखाए गए अंकों से बदलें); OVERLOAD: X। पहली और अंतिम पंक्ति का X एक ही लिंक अक्षर होना चाहिए।",
    },
    "ko": {
        "FRACTURE / DUAL-LIMIT ENERGY ROUTING": "프랙처 / 이중 한계 에너지 경로",
        "Global reactor limit:": "전역 원자로 한도:",
        "units.": "단위.",
        "Each link also displays its own BUS CAP.": "각 링크에는 개별 BUS CAP도 표시됩니다.",
        "A link is safe only when its load is at or below both the global reactor limit and its local bus cap; exceeding either limit overloads it.": "링크는 부하가 전역 원자로 한도와 로컬 버스 용량 모두 이하일 때만 안전합니다. 둘 중 하나라도 초과하면 과부하입니다.",
        "Boundary rule: equality with either limit is safe; only a strictly greater load violates that limit.": "경계 규칙: 어느 한도와 같으면 안전하며, 한도를 엄격히 초과할 때만 위반입니다.",
        "First line must be exactly: LINK X IS OVERLOADED. Then explain the overloaded link's exact load, global limit and local bus cap, and why every other link satisfies both constraints. You may inspect the crystal controls to validate your diagnosis.": "첫 줄에는 정확히 LINK X IS OVERLOADED라고 입력하세요. 이어서 과부하 링크의 정확한 부하, 전역 한도와 로컬 버스 용량을 설명하고 다른 모든 링크가 두 조건을 만족하는 이유를 설명하세요. 수정 제어를 살펴 진단을 검증할 수 있습니다.",
        "IMPOSSIBLE: On separate lines, add the exact certificates: AUDIT: A=load/buscap; B=load/buscap; ... (include every link in alphabetical order and replace both values with their displayed numbers); OVERLOAD: X. The X in the first and last lines must be the same link letter.": "불가능: 별도의 줄에 다음 증명을 정확히 추가하세요: AUDIT: A=load/buscap; B=load/buscap; ... (모든 링크를 알파벳순으로 포함하고 두 값을 화면의 실제 수치로 바꾸세요); OVERLOAD: X. 첫 번째와 마지막 줄의 X는 같은 링크 문자여야 합니다.",
    },
}
for _locale, _copy in _DUAL_LIMIT_FRACTURE_COPY.items():
    _PROMPT_COPY[_locale].update(_copy)

_FRACTURE_TELEMETRY_INTRO_COPY = {
    "vi": "Mỗi dòng đều hiển thị chỉ số giới hạn riêng của liên kết.",
    "ja": "各行にはリンクごとのローカル上限値が表示されています。",
    "zh-CN": "每一行都包含该链路独立的本地容量读数。",
    "hi": "हर पंक्ति में उस लिंक की अलग स्थानीय सीमा का मान दिया गया है।",
    "ko": "각 행에는 해당 링크의 개별 로컬 한도 값이 표시됩니다.",
}
for _locale, _translation in _FRACTURE_TELEMETRY_INTRO_COPY.items():
    _PROMPT_COPY[_locale]["Every row includes a separate local capacity reading."] = _translation


_WORD_LIMIT_TEMPLATES = {
    "vi": {
        "paradox": "Viết phần giải thích dài {minimum}–140 tiếng (tách bằng dấu cách), tập trung vào đường chứng minh và không kể lại toàn bộ dữ kiện.",
        "fracture": "Viết phần chứng minh dài {minimum}–140 tiếng (tách bằng dấu cách), nêu chính xác tải của liên kết quá tải và giới hạn lò phản ứng, đồng thời giải thích vì sao mọi liên kết khác đều an toàn.",
        "fracture_dual": "Viết phần chứng minh dài {minimum}–140 tiếng (tách bằng dấu cách), nêu chính xác tải, giới hạn lò phản ứng toàn cục và bus cap cục bộ của liên kết quá tải; giải thích vì sao các liên kết còn lại thỏa cả hai ngưỡng.",
        "cipher": "Sau đó viết phần chứng minh dài {minimum}–140 tiếng (tách bằng dấu cách), giải thích khóa đã tìm được, văn bản trung gian sau khi đảo ngược Vigenère và bước giải mã Caesar cuối cùng.",
    },
    "ja": {
        "paradox": "{minimum_chars}～350文字で証明の説明を書き、因果経路に焦点を当ててください。",
        "fracture": "過負荷リンクの正確な負荷値とリアクター上限を示し、他のすべてのリンクが安全な理由を{minimum_chars}～350文字で証明してください。",
        "fracture_dual": "過負荷リンクの負荷、リアクター全体上限、ローカルバス上限を正確に示し、他のリンクが両方の条件を満たす理由を{minimum_chars}～350文字で説明してください。",
        "cipher": "続けて、判明した鍵、ヴィジュネル逆変換後の中間テキスト、最後のシーザー復号を{minimum_chars}～350文字で説明してください。",
    },
    "zh-CN": {
        "paradox": "请用{minimum_chars}–420字撰写证明说明，重点解释因果路径，不要复述全部资料。",
        "fracture": "写出{minimum_chars}–420字的证明，列明过载链路的准确负载和反应堆上限，并解释其他所有链路为何安全。",
        "fracture_dual": "写出{minimum_chars}–420字的证明，列明过载链路的准确负载、全局反应堆上限和本地母线容量，并解释其他链路为何同时满足两项限制。",
        "cipher": "然后用{minimum_chars}–420字证明你的解法，说明找到的密钥、逆转维吉尼亚层后的中间文本，以及最后撤销凯撒位移的过程。",
    },
    "hi": {
        "paradox": "{minimum}–140 शब्दों में प्रमाण की व्याख्या लिखें और कारणात्मक मार्ग पर ध्यान दें।",
        "fracture": "ओवरलोड लिंक का सटीक लोड और रिएक्टर सीमा बताते हुए {minimum}–140 शब्दों का प्रमाण दें और समझाएँ कि बाकी सभी लिंक सुरक्षित क्यों हैं।",
        "fracture_dual": "ओवरलोड लिंक का सटीक लोड, वैश्विक रिएक्टर सीमा और स्थानीय बस कैप बताते हुए {minimum}–140 शब्दों का प्रमाण दें और समझाएँ कि बाकी सभी लिंक दोनों सीमाएँ क्यों पूरी करते हैं।",
        "cipher": "फिर प्राप्त कुंजी, Vigenère उलटने के बाद के मध्यवर्ती पाठ और अंतिम Caesar उलटाव को समझाते हुए {minimum}–140 शब्दों का प्रमाण दें।",
    },
    "ko": {
        "paradox": "{minimum}~140단어로 증명 설명을 작성하고 인과 경로에 집중하세요.",
        "fracture": "과부하 링크의 정확한 부하량과 반응로 한계를 제시하고 다른 모든 링크가 안전한 이유를 {minimum}~140단어로 증명하세요.",
        "fracture_dual": "과부하 링크의 정확한 부하, 전역 원자로 한도와 로컬 버스 용량을 제시하고 다른 링크가 두 한도를 모두 만족하는 이유를 {minimum}~140단어로 증명하세요.",
        "cipher": "그런 다음 복구한 키, 비제네르 역변환 후의 중간 텍스트, 마지막 카이사르 역변환을 설명하는 {minimum}~140단어의 증명을 작성하세요.",
    },
}


_CIPHER_FIRST_LINE_COPY = {
    "vi": "Dòng đầu tiên chỉ được chứa chính xác cụm từ lưu trữ đã giải mã.",
    "ja": "1行目には復号したアーカイブの語句のみを正確に記入してください。",
    "zh-CN": "第一行只能填写准确解出的档案短语。",
    "hi": "पहली पंक्ति में केवल सटीक डिकोड किया गया संग्रह-वाक्यांश लिखें।",
    "ko": "첫 번째 줄에는 정확히 해독한 보관 문구만 입력하세요.",
}


_ARENA_COPY = {
 "vi": {
  "a collapsing observatory":"đài quan sát đang sụp đổ","the drowned archive":"kho lưu trữ chìm dưới nước","a fractured moon":"mặt trăng rạn vỡ","the inverted citadel":"thành trì đảo ngược","a silent orbital foundry":"xưởng quỹ đạo tĩnh lặng","the eclipse chamber":"buồng nhật thực","a gravity-warped library":"thư viện bị bẻ cong trọng lực","the prism cathedral":"thánh đường lăng kính","a derelict starship":"phi thuyền bỏ hoang","the event-horizon bridge":"cây cầu chân trời sự kiện","a frozen reactor vault":"hầm lò phản ứng đóng băng","the nebula forge":"lò rèn tinh vân","the shattered ringworld":"thế giới vòng nhẫn tan vỡ","a mirror dimension":"chiều không gian phản chiếu","the chronal prison":"nhà ngục thời gian","the last beacon station":"trạm đèn hiệu cuối cùng","a submerged engine hall":"đại sảnh động cơ ngập nước","the void garden":"khu vườn hư không","the broken constellation":"chòm sao tan vỡ","the singularity platform":"nền tảng điểm kỳ dị",
 },
 "ja": {
  "a collapsing observatory":"崩壊しつつある天文台","the drowned archive":"水没したアーカイブ","a fractured moon":"砕けた月","the inverted citadel":"反転した城塞","a silent orbital foundry":"静寂の軌道工場","the eclipse chamber":"蝕の間","a gravity-warped library":"重力が歪んだ図書館","the prism cathedral":"プリズム大聖堂","a derelict starship":"放棄された宇宙船","the event-horizon bridge":"事象の地平線の橋","a frozen reactor vault":"凍結した炉心保管庫","the nebula forge":"星雲の鍛冶場","the shattered ringworld":"砕けたリングワールド","a mirror dimension":"鏡像次元","the chronal prison":"時間牢獄","the last beacon station":"最後のビーコン基地","a submerged engine hall":"水没した機関ホール","the void garden":"虚無の庭","the broken constellation":"壊れた星座","the singularity platform":"特異点プラットフォーム",
 },
 "zh-CN": {
  "a collapsing observatory":"正在坍塌的天文台","the drowned archive":"被淹没的档案馆","a fractured moon":"破碎的月球","the inverted citadel":"倒置堡垒","a silent orbital foundry":"寂静的轨道铸造厂","the eclipse chamber":"日蚀密室","a gravity-warped library":"重力扭曲的图书馆","the prism cathedral":"棱镜大教堂","a derelict starship":"废弃星舰","the event-horizon bridge":"事件视界之桥","a frozen reactor vault":"冻结的反应堆仓库","the nebula forge":"星云锻造场","the shattered ringworld":"破碎的环世界","a mirror dimension":"镜像维度","the chronal prison":"时间牢笼","the last beacon station":"最后的信标站","a submerged engine hall":"被淹没的引擎大厅","the void garden":"虚空花园","the broken constellation":"破碎的星座","the singularity platform":"奇点平台",
 },
 "hi": {
  "a collapsing observatory":"ढहती वेधशाला","the drowned archive":"डूबा हुआ अभिलेखागार","a fractured moon":"खंडित चंद्रमा","the inverted citadel":"उलटा दुर्ग","a silent orbital foundry":"मौन कक्षीय कारखाना","the eclipse chamber":"ग्रहण कक्ष","a gravity-warped library":"गुरुत्वाकर्षण से विकृत पुस्तकालय","the prism cathedral":"प्रिज़्म गिरजाघर","a derelict starship":"परित्यक्त अंतरिक्षयान","the event-horizon bridge":"इवेंट होराइज़न पुल","a frozen reactor vault":"जमा हुआ रिएक्टर कक्ष","the nebula forge":"नीहारिका भट्ठी","the shattered ringworld":"टूटी हुई वलय-दुनिया","a mirror dimension":"दर्पण आयाम","the chronal prison":"कालिक कारागार","the last beacon station":"अंतिम संकेत-चौकी","a submerged engine hall":"जलमग्न इंजन कक्ष","the void garden":"शून्य उद्यान","the broken constellation":"टूटा तारामंडल","the singularity platform":"विलक्षणता मंच",
 },
 "ko": {
  "a collapsing observatory":"붕괴하는 천문대","the drowned archive":"침수된 기록 보관소","a fractured moon":"균열 난 달","the inverted citadel":"뒤집힌 성채","a silent orbital foundry":"고요한 궤도 주조소","the eclipse chamber":"식의 방","a gravity-warped library":"중력이 뒤틀린 도서관","the prism cathedral":"프리즘 대성당","a derelict starship":"버려진 우주선","the event-horizon bridge":"사건의 지평선 다리","a frozen reactor vault":"얼어붙은 원자로 금고","the nebula forge":"성운 대장간","the shattered ringworld":"부서진 링월드","a mirror dimension":"거울 차원","the chronal prison":"시간 감옥","the last beacon station":"마지막 신호소","a submerged engine hall":"침수된 엔진 홀","the void garden":"공허의 정원","the broken constellation":"부서진 별자리","the singularity platform":"특이점 플랫폼",
 },
}

_RAID_PROTOCOL_COPY = {
    "vi": {
        "Encoded doctrine protocol:": "Mật mã học thuyết:",
        "Decode each value with x = ": "Giải mã từng giá trị theo công thức x = ",
        "Action key: 0=ATTACK, 1=DEFEND, 2=SKILL, 3=INTERRUPT": "Bảng hành động: 0=ATTACK (TẤN CÔNG), 1=DEFEND (PHÒNG THỦ), 2=SKILL (KỸ NĂNG), 3=INTERRUPT (NGẮT)"
    },
    "ja": {
        "Encoded doctrine protocol:": "符号化された戦術プロトコル：",
        "Decode each value with x = ": "各値を次の式で復号：x = ",
        "Action key: 0=ATTACK, 1=DEFEND, 2=SKILL, 3=INTERRUPT": "アクションキー：0=ATTACK（攻撃）、1=DEFEND（防御）、2=SKILL（スキル）、3=INTERRUPT（妨害）"
    },
    "zh-CN": {
        "Encoded doctrine protocol:": "编码战术协议：",
        "Decode each value with x = ": "使用以下公式解码每个数值：x = ",
        "Action key: 0=ATTACK, 1=DEFEND, 2=SKILL, 3=INTERRUPT": "动作对照：0=ATTACK（攻击），1=DEFEND（防御），2=SKILL（技能），3=INTERRUPT（打断）"
    },
    "hi": {
        "Encoded doctrine protocol:": "कूटबद्ध रणनीति प्रोटोकॉल:",
        "Decode each value with x = ": "हर मान को इस सूत्र से डिकोड करें: x = ",
        "Action key: 0=ATTACK, 1=DEFEND, 2=SKILL, 3=INTERRUPT": "क्रिया कुंजी: 0=ATTACK (हमला), 1=DEFEND (बचाव), 2=SKILL (कौशल), 3=INTERRUPT (रोकना)"
    },
    "ko": {
        "Encoded doctrine protocol:": "암호화된 전술 프로토콜:",
        "Decode each value with x = ": "각 값을 다음 식으로 해독하세요: x = ",
        "Action key: 0=ATTACK, 1=DEFEND, 2=SKILL, 3=INTERRUPT": "행동 키: 0=ATTACK(공격), 1=DEFEND(방어), 2=SKILL(스킬), 3=INTERRUPT(차단)"
    }
}

_COUNT_TEMPLATES = {
    "vi": "{events} sự kiện · {links} liên kết đã xác minh",
    "ja": "{events}件のイベント · 検証済みリンク {links} 件",
    "zh-CN": "{events} 个事件 · {links} 条已验证关联",
    "hi": "{events} घटनाएँ · {links} सत्यापित कड़ियाँ",
    "ko": "사건 {events}개 · 검증된 연결 {links}개",
}

_DYNAMIC_ARCADE_COPY = {
 "vi": {
  "the hunter constellation":"chòm sao Thợ Săn","the constellation that contains Vega":"chòm sao chứa Vega","the bright star in Lyra":"ngôi sao sáng trong chòm Thiên Cầm","the brightest star in the night sky":"ngôi sao sáng nhất bầu trời đêm","the chained princess constellation":"chòm sao Công Chúa Bị Xiềng Xích","a rapidly rotating neutron star":"sao neutron quay rất nhanh","the point directly overhead":"điểm nằm thẳng phía trên đầu người quan sát","the W-shaped northern constellation":"chòm sao phương Bắc hình chữ W","the zodiac constellation pointing toward the Milky Way's center":"chòm sao hoàng đạo hướng về tâm Ngân Hà","the small northern constellation named for a three-sided shape":"chòm sao phương Bắc nhỏ mang tên hình tam giác","a facility for observing celestial objects":"cơ sở quan sát thiên thể","Saturn's irregularly shaped moon":"mặt trăng có hình dạng bất thường của Sao Thổ","the annual meteor shower that peaks in August":"mưa sao băng hằng năm đạt cực đại vào tháng Tám","relating to Earth's equator":"thuộc về đường xích đạo Trái Đất","a named pattern of stars in the sky":"nhóm sao trên bầu trời được đặt tên",
  "Incident":"Sự cố","Hostile:":"Đối thủ:","Arena:":"Đấu trường:","Party integrity:":"Sinh lực đội:","Warden integrity:":"Sinh lực Hộ vệ:","Skill energy:":"Năng lượng kỹ năng:","Environmental anomaly:":"Dị thường môi trường:","Telegraphed sequence:":"Chuỗi hành động được báo trước:","Doctrine:":"Học thuyết:","Compare each LOAD with the single REACTOR LIMIT; every BUS CAP is identical.":"So sánh từng LOAD với REACTOR LIMIT duy nhất; mọi BUS CAP đều giống nhau.","A LOAD above the REACTOR LIMIT is OVERLOADED; a LOAD at or below it is SAFE.":"LOAD cao hơn REACTOR LIMIT là OVERLOADED; LOAD bằng hoặc thấp hơn là SAFE.","Only one limit is active; there is no phase bonus or second limit to apply.":"Chỉ có một giới hạn hoạt động; không có thưởng pha hoặc giới hạn thứ hai.","BEGINNER KEY: CHARGE → DEFEND; GUARD → ATTACK; CHANNEL → SKILL.":"BẢNG PHẢN ỨNG: CHARGE → PHÒNG THỦ; GUARD → TẤN CÔNG; CHANNEL → KỸ NĂNG.","BEGINNER KEY: CHARGE → INTERRUPT; GUARD → ATTACK; CHANNEL → SKILL.":"BẢNG PHẢN ỨNG: CHARGE → NGẮT; GUARD → TẤN CÔNG; CHANNEL → KỸ NĂNG.",
  "Fortress Counter":"Phản Kích Pháo Đài","Disruption Breach":"Đột Phá Gián Đoạn","Overload Reversal":"Đảo Ngược Quá Tải","Precision Guard":"Phòng Thủ Chính Xác",
  "Brace against CHARGE, strike during GUARD, and rupture CHANNEL with a charged skill":"Phòng thủ trước CHARGE, tấn công khi GUARD và phá CHANNEL bằng kỹ năng tích năng lượng",
  "Interrupt CHARGE, strike during GUARD, and rupture CHANNEL with a charged skill":"Ngắt CHARGE, tấn công khi GUARD và phá CHANNEL bằng kỹ năng tích năng lượng",
  "Use a charged skill against CHARGE, strike during GUARD, and interrupt CHANNEL":"Dùng kỹ năng tích năng lượng chống CHARGE, tấn công khi GUARD và ngắt CHANNEL",
  "Defend against CHARGE, use a charged skill during GUARD, and interrupt CHANNEL":"Phòng thủ trước CHARGE, dùng kỹ năng tích năng lượng khi GUARD và ngắt CHANNEL",
  "gravity reverses after each telegraph":"trọng lực đảo chiều sau mỗi đòn báo trước","the arena leaks unstable energy":"đấu trường rò rỉ năng lượng bất ổn","visibility is reduced by spectral interference":"tầm nhìn suy giảm do nhiễu phổ","the floor shifts between turns":"sàn đấu dịch chuyển giữa các lượt","chronal echoes repeat the previous intent":"tiếng vọng thời gian lặp lại hành động trước đó","the reactor periodically surges":"lò phản ứng tăng vọt năng lượng theo chu kỳ","the Warden's signals arrive out of phase":"tín hiệu của Hộ vệ đến lệch pha","dimensional static masks weak signals":"nhiễu không gian che khuất tín hiệu yếu","the arena drains unused energy":"đấu trường rút cạn năng lượng chưa dùng","the party's formation is under pressure":"đội hình chịu áp lực","the core emits misleading decoy pulses":"lõi phát xung mồi đánh lạc hướng","the battlefield distorts distance":"chiến trường bóp méo khoảng cách","residual energy amplifies the next strike":"năng lượng dư khuếch đại đòn tiếp theo","the Warden is protected by a phase veil":"Hộ vệ được bảo vệ bởi màn chắn lệch pha","the environment destabilizes after every missed response":"môi trường mất ổn định sau mỗi lần phản ứng sai",
  "LINK X IS OVERLOADED":"LIÊN KẾT X BỊ QUÁ TẢI"
 },
 "ja": {
  "the hunter constellation":"狩人の星座","the constellation that contains Vega":"ベガを含む星座","the bright star in Lyra":"こと座の明るい星","the brightest star in the night sky":"夜空で最も明るい恒星","the chained princess constellation":"鎖につながれた王女の星座","a rapidly rotating neutron star":"高速で回転する中性子星","the point directly overhead":"観測者の真上にある点","the W-shaped northern constellation":"W字型の北天の星座","the zodiac constellation pointing toward the Milky Way's center":"天の川銀河の中心を指す黄道星座","the small northern constellation named for a three-sided shape":"三角形にちなんだ小さな北天の星座","a facility for observing celestial objects":"天体を観測する施設","Saturn's irregularly shaped moon":"不規則な形をした土星の衛星","the annual meteor shower that peaks in August":"8月に極大を迎える毎年の流星群","relating to Earth's equator":"地球の赤道に関する","a named pattern of stars in the sky":"名前が付けられた星の並び",
  "Incident":"事件","Hostile:":"敵対者：","Arena:":"戦場：","Party integrity:":"パーティ耐久値：","Warden integrity:":"ウォーデン耐久値：","Skill energy:":"スキルエネルギー：","Environmental anomaly:":"環境異常：","Telegraphed sequence:":"予告された行動順：","Doctrine:":"戦術：","Compare each LOAD with the single REACTOR LIMIT; every BUS CAP is identical.":"各LOADを唯一のREACTOR LIMITと比較します。すべてのBUS CAPは同じです。","A LOAD above the REACTOR LIMIT is OVERLOADED; a LOAD at or below it is SAFE.":"REACTOR LIMITを超えるLOADはOVERLOADED、以下ならSAFEです。","Only one limit is active; there is no phase bonus or second limit to apply.":"有効な制限は1つだけです。位相ボーナスや第2の制限はありません。","BEGINNER KEY: CHARGE → DEFEND; GUARD → ATTACK; CHANNEL → SKILL.":"初心者向け対応表：CHARGE → 防御；GUARD → 攻撃；CHANNEL → スキル。","BEGINNER KEY: CHARGE → INTERRUPT; GUARD → ATTACK; CHANNEL → SKILL.":"初心者向け対応表：CHARGE → 中断；GUARD → 攻撃；CHANNEL → スキル。",
  "Fortress Counter":"要塞カウンター","Disruption Breach":"妨害突破","Overload Reversal":"過負荷反転","Precision Guard":"精密防御",
  "Brace against CHARGE, strike during GUARD, and rupture CHANNEL with a charged skill":"CHARGEを防御し、GUARD中に攻撃し、チャージスキルでCHANNELを破る",
  "Interrupt CHARGE, strike during GUARD, and rupture CHANNEL with a charged skill":"CHARGEを中断し、GUARD中に攻撃し、チャージスキルでCHANNELを破る",
  "Use a charged skill against CHARGE, strike during GUARD, and interrupt CHANNEL":"CHARGEにはチャージスキルを使い、GUARD中に攻撃し、CHANNELを中断する",
  "Defend against CHARGE, use a charged skill during GUARD, and interrupt CHANNEL":"CHARGEを防御し、GUARD中にチャージスキルを使い、CHANNELを中断する",
  "gravity reverses after each telegraph":"予告行動のたびに重力が反転する","the arena leaks unstable energy":"戦場から不安定なエネルギーが漏れる","visibility is reduced by spectral interference":"スペクトル干渉で視界が悪化する","the floor shifts between turns":"ターンごとに床が移動する","chronal echoes repeat the previous intent":"時間の残響が直前の行動を繰り返す","the reactor periodically surges":"リアクターが周期的に急上昇する","the Warden's signals arrive out of phase":"ウォーデンの信号が位相ずれで届く","dimensional static masks weak signals":"次元ノイズが弱い信号を覆い隠す","the arena drains unused energy":"戦場が未使用エネルギーを吸収する","the party's formation is under pressure":"パーティ編成に圧力がかかる","the core emits misleading decoy pulses":"コアが偽のパルスを放つ","the battlefield distorts distance":"戦場が距離を歪める","residual energy amplifies the next strike":"残留エネルギーが次の攻撃を強化する","the Warden is protected by a phase veil":"ウォーデンは位相のヴェールに守られている","the environment destabilizes after every missed response":"対応を誤るたびに環境が不安定になる",
  "LINK X IS OVERLOADED":"リンクXが過負荷"
 },
 "zh-CN": {
  "the hunter constellation":"猎户座","the constellation that contains Vega":"包含织女星的天琴座","the bright star in Lyra":"天琴座中的亮星","the brightest star in the night sky":"夜空中最亮的恒星","the chained princess constellation":"被锁链束缚的公主星座","a rapidly rotating neutron star":"快速旋转的中子星","the point directly overhead":"观测者头顶正上方的点","the W-shaped northern constellation":"呈W形的北天星座","the zodiac constellation pointing toward the Milky Way's center":"指向银河系中心的黄道星座","the small northern constellation named for a three-sided shape":"以三边形命名的小型北天星座","a facility for observing celestial objects":"观测天体的设施","Saturn's irregularly shaped moon":"土星上一颗形状不规则的卫星","the annual meteor shower that peaks in August":"每年八月达到极盛的流星雨","relating to Earth's equator":"与地球赤道有关","a named pattern of stars in the sky":"天空中具有名称的一组星体图案",
  "Incident":"事件","Hostile:":"敌方：","Arena:":"战场：","Party integrity:":"队伍生命值：","Warden integrity:":"守卫生命值：","Skill energy:":"技能能量：","Environmental anomaly:":"环境异常：","Telegraphed sequence:":"预告行动序列：","Doctrine:":"战术准则：","Compare each LOAD with the single REACTOR LIMIT; every BUS CAP is identical.":"将每个 LOAD 与唯一的 REACTOR LIMIT 比较；所有 BUS CAP 都相同。","A LOAD above the REACTOR LIMIT is OVERLOADED; a LOAD at or below it is SAFE.":"LOAD 高于 REACTOR LIMIT 时为 OVERLOADED；等于或低于时为 SAFE。","Only one limit is active; there is no phase bonus or second limit to apply.":"当前只有一个生效限制；无需考虑相位加成或第二个限制。","BEGINNER KEY: CHARGE → DEFEND; GUARD → ATTACK; CHANNEL → SKILL.":"入门应对表：CHARGE → 防御；GUARD → 攻击；CHANNEL → 技能。","BEGINNER KEY: CHARGE → INTERRUPT; GUARD → ATTACK; CHANNEL → SKILL.":"入门应对表：CHARGE → 打断；GUARD → 攻击；CHANNEL → 技能。",
  "Fortress Counter":"堡垒反击","Disruption Breach":"扰乱突破","Overload Reversal":"过载逆转","Precision Guard":"精准防御",
  "Brace against CHARGE, strike during GUARD, and rupture CHANNEL with a charged skill":"防御CHARGE，在GUARD期间攻击，并用蓄能技能击破CHANNEL",
  "Interrupt CHARGE, strike during GUARD, and rupture CHANNEL with a charged skill":"打断CHARGE，在GUARD期间攻击，并用蓄能技能击破CHANNEL",
  "Use a charged skill against CHARGE, strike during GUARD, and interrupt CHANNEL":"对抗CHARGE时使用蓄能技能，在GUARD期间攻击，并打断CHANNEL",
  "Defend against CHARGE, use a charged skill during GUARD, and interrupt CHANNEL":"防御CHARGE，在GUARD期间使用蓄能技能，并打断CHANNEL",
  "gravity reverses after each telegraph":"每次预告行动后重力都会反转","the arena leaks unstable energy":"战场正在泄漏不稳定能量","visibility is reduced by spectral interference":"光谱干扰降低能见度","the floor shifts between turns":"地板会在回合之间移动","chronal echoes repeat the previous intent":"时间回声会重复上一次行动意图","the reactor periodically surges":"反应堆会周期性地能量激增","the Warden's signals arrive out of phase":"守卫信号以错相状态抵达","dimensional static masks weak signals":"维度杂波掩盖微弱信号","the arena drains unused energy":"战场会吸收未使用的能量","the party's formation is under pressure":"队伍阵型正承受压力","the core emits misleading decoy pulses":"核心会发出误导性的诱饵脉冲","the battlefield distorts distance":"战场会扭曲距离","residual energy amplifies the next strike":"残余能量会强化下一次攻击","the Warden is protected by a phase veil":"守卫受到相位帷幕保护","the environment destabilizes after every missed response":"每次应对失误后环境都会变得不稳定",
  "LINK X IS OVERLOADED":"链路X过载"
 },
 "hi": {
  "the hunter constellation":"शिकारी तारामंडल","the constellation that contains Vega":"वेगा वाला तारामंडल","the bright star in Lyra":"लाइरा का चमकीला तारा","the brightest star in the night sky":"रात के आकाश का सबसे चमकीला तारा","the chained princess constellation":"जंजीरों में बँधी राजकुमारी का तारामंडल","a rapidly rotating neutron star":"तेज़ी से घूमता न्यूट्रॉन तारा","the point directly overhead":"पर्यवेक्षक के ठीक ऊपर का बिंदु","the W-shaped northern constellation":"W आकार का उत्तरी तारामंडल","the zodiac constellation pointing toward the Milky Way's center":"आकाशगंगा के केंद्र की ओर संकेत करने वाला राशि तारामंडल","the small northern constellation named for a three-sided shape":"तीन भुजाओं के आकार पर नामित छोटा उत्तरी तारामंडल","a facility for observing celestial objects":"खगोलीय पिंडों का निरीक्षण करने की सुविधा","Saturn's irregularly shaped moon":"शनि का अनियमित आकार वाला चंद्रमा","the annual meteor shower that peaks in August":"अगस्त में चरम पर पहुँचने वाली वार्षिक उल्का-वर्षा","relating to Earth's equator":"पृथ्वी की भूमध्य रेखा से संबंधित","a named pattern of stars in the sky":"आकाश में तारों का नामित समूह",
  "Incident":"घटना कोड","Hostile:":"शत्रु:","Arena:":"युद्धक्षेत्र:","Party integrity:":"दल का स्वास्थ्य:","Warden integrity:":"वार्डन का स्वास्थ्य:","Skill energy:":"कौशल ऊर्जा:","Environmental anomaly:":"पर्यावरणीय विसंगति:","Telegraphed sequence:":"पूर्व-सूचित क्रम:","Doctrine:":"रणनीति:","Compare each LOAD with the single REACTOR LIMIT; every BUS CAP is identical.":"हर LOAD की तुलना एकमात्र REACTOR LIMIT से करें; सभी BUS CAP समान हैं।","A LOAD above the REACTOR LIMIT is OVERLOADED; a LOAD at or below it is SAFE.":"REACTOR LIMIT से अधिक LOAD OVERLOADED है; बराबर या कम LOAD SAFE है।","Only one limit is active; there is no phase bonus or second limit to apply.":"केवल एक सीमा सक्रिय है; कोई फेज़ बोनस या दूसरी सीमा लागू नहीं होती।","BEGINNER KEY: CHARGE → DEFEND; GUARD → ATTACK; CHANNEL → SKILL.":"शुरुआती प्रतिक्रिया कुंजी: CHARGE → बचाव; GUARD → हमला; CHANNEL → कौशल।","BEGINNER KEY: CHARGE → INTERRUPT; GUARD → ATTACK; CHANNEL → SKILL.":"शुरुआती प्रतिक्रिया कुंजी: CHARGE → बाधित करें; GUARD → हमला; CHANNEL → कौशल।",
  "Fortress Counter":"किले का पलटवार","Disruption Breach":"विघटन भेदन","Overload Reversal":"अधिभार पलटाव","Precision Guard":"सटीक रक्षा",
  "Brace against CHARGE, strike during GUARD, and rupture CHANNEL with a charged skill":"CHARGE के विरुद्ध बचाव करें, GUARD के दौरान प्रहार करें और चार्ज कौशल से CHANNEL तोड़ें",
  "Interrupt CHARGE, strike during GUARD, and rupture CHANNEL with a charged skill":"CHARGE रोकें, GUARD के दौरान प्रहार करें और चार्ज कौशल से CHANNEL तोड़ें",
  "Use a charged skill against CHARGE, strike during GUARD, and interrupt CHANNEL":"CHARGE के विरुद्ध चार्ज कौशल चलाएँ, GUARD के दौरान प्रहार करें और CHANNEL रोकें",
  "Defend against CHARGE, use a charged skill during GUARD, and interrupt CHANNEL":"CHARGE से बचाव करें, GUARD के दौरान चार्ज कौशल चलाएँ और CHANNEL रोकें",
  "gravity reverses after each telegraph":"हर पूर्व-सूचित हमले के बाद गुरुत्व उलट जाता है","the arena leaks unstable energy":"युद्धक्षेत्र से अस्थिर ऊर्जा रिसती है","visibility is reduced by spectral interference":"वर्णक्रमीय व्यवधान से दृश्यता घटती है","the floor shifts between turns":"हर चरण के बीच फर्श खिसकता है","chronal echoes repeat the previous intent":"कालिक प्रतिध्वनियाँ पिछली कार्रवाई दोहराती हैं","the reactor periodically surges":"रिएक्टर समय-समय पर ऊर्जा उछालता है","the Warden's signals arrive out of phase":"वार्डन के संकेत अलग चरण में पहुँचते हैं","dimensional static masks weak signals":"आयामी शोर कमज़ोर संकेतों को ढक देता है","the arena drains unused energy":"युद्धक्षेत्र अप्रयुक्त ऊर्जा खींच लेता है","the party's formation is under pressure":"दल की संरचना दबाव में है","the core emits misleading decoy pulses":"कोर भ्रामक नकली पल्स छोड़ता है","the battlefield distorts distance":"युद्धभूमि दूरी को विकृत करती है","residual energy amplifies the next strike":"शेष ऊर्जा अगले प्रहार को बढ़ाती है","the Warden is protected by a phase veil":"वार्डन चरण-आवरण से सुरक्षित है","the environment destabilizes after every missed response":"हर गलत प्रतिक्रिया के बाद वातावरण अस्थिर हो जाता है",
  "LINK X IS OVERLOADED":"लिंक X ओवरलोड है"
 },
 "ko": {
  "the hunter constellation":"사냥꾼자리","the constellation that contains Vega":"베가를 포함한 거문고자리","the bright star in Lyra":"거문고자리의 밝은 별","the brightest star in the night sky":"밤하늘에서 가장 밝은 별","the chained princess constellation":"사슬에 묶인 공주의 별자리","a rapidly rotating neutron star":"빠르게 회전하는 중성자별","the point directly overhead":"관측자 바로 위의 지점","the W-shaped northern constellation":"W자 모양의 북쪽 별자리","the zodiac constellation pointing toward the Milky Way's center":"은하수 중심을 향하는 황도 별자리","the small northern constellation named for a three-sided shape":"세 변의 모양에서 이름을 딴 작은 북쪽 별자리","a facility for observing celestial objects":"천체를 관측하는 시설","Saturn's irregularly shaped moon":"불규칙한 모양의 토성 위성","the annual meteor shower that peaks in August":"매년 8월에 절정을 이루는 유성우","relating to Earth's equator":"지구의 적도와 관련된","a named pattern of stars in the sky":"이름이 붙은 하늘의 별 무리",
  "Incident":"사건","Hostile:":"적대자:","Arena:":"전장:","Party integrity:":"파티 체력:","Warden integrity:":"워든 체력:","Skill energy:":"스킬 에너지:","Environmental anomaly:":"환경 이상:","Telegraphed sequence:":"예고된 행동 순서:","Doctrine:":"전술 교리:","Compare each LOAD with the single REACTOR LIMIT; every BUS CAP is identical.":"각 LOAD를 단일 REACTOR LIMIT와 비교하세요. 모든 BUS CAP는 동일합니다.","A LOAD above the REACTOR LIMIT is OVERLOADED; a LOAD at or below it is SAFE.":"REACTOR LIMIT보다 높은 LOAD는 OVERLOADED이며, 같거나 낮으면 SAFE입니다.","Only one limit is active; there is no phase bonus or second limit to apply.":"활성 제한은 하나뿐이며 위상 보너스나 두 번째 제한은 없습니다.","BEGINNER KEY: CHARGE → DEFEND; GUARD → ATTACK; CHANNEL → SKILL.":"초보자 대응표: CHARGE → 방어; GUARD → 공격; CHANNEL → 스킬.","BEGINNER KEY: CHARGE → INTERRUPT; GUARD → ATTACK; CHANNEL → SKILL.":"초보자 대응표: CHARGE → 차단; GUARD → 공격; CHANNEL → 스킬.",
  "Fortress Counter":"요새 반격","Disruption Breach":"교란 돌파","Overload Reversal":"과부하 역전","Precision Guard":"정밀 방어",
  "Brace against CHARGE, strike during GUARD, and rupture CHANNEL with a charged skill":"CHARGE를 방어하고 GUARD 중 공격하며 충전 스킬로 CHANNEL을 파괴하세요",
  "Interrupt CHARGE, strike during GUARD, and rupture CHANNEL with a charged skill":"CHARGE를 차단하고 GUARD 중 공격하며 충전 스킬로 CHANNEL을 파괴하세요",
  "Use a charged skill against CHARGE, strike during GUARD, and interrupt CHANNEL":"CHARGE에는 충전 스킬을 사용하고 GUARD 중 공격하며 CHANNEL을 차단하세요",
  "Defend against CHARGE, use a charged skill during GUARD, and interrupt CHANNEL":"CHARGE를 방어하고 GUARD 중 충전 스킬을 사용하며 CHANNEL을 차단하세요",
  "gravity reverses after each telegraph":"예고 행동이 끝날 때마다 중력이 반전됩니다","the arena leaks unstable energy":"전장에서 불안정한 에너지가 누출됩니다","visibility is reduced by spectral interference":"스펙트럼 간섭으로 시야가 감소합니다","the floor shifts between turns":"턴 사이에 바닥이 이동합니다","chronal echoes repeat the previous intent":"시간의 메아리가 이전 행동을 반복합니다","the reactor periodically surges":"원자로가 주기적으로 급증합니다","the Warden's signals arrive out of phase":"워든의 신호가 위상 어긋남 상태로 도착합니다","dimensional static masks weak signals":"차원 잡음이 약한 신호를 가립니다","the arena drains unused energy":"전장이 사용하지 않은 에너지를 흡수합니다","the party's formation is under pressure":"파티 진형이 압박을 받고 있습니다","the core emits misleading decoy pulses":"코어가 혼란을 주는 미끼 펄스를 방출합니다","the battlefield distorts distance":"전장이 거리를 왜곡합니다","residual energy amplifies the next strike":"잔류 에너지가 다음 공격을 증폭합니다","the Warden is protected by a phase veil":"워든이 위상 장막으로 보호받고 있습니다","the environment destabilizes after every missed response":"대응을 놓칠 때마다 환경이 불안정해집니다",
  "LINK X IS OVERLOADED":"링크 X 과부하"
 },
}

_PROMPT_COPY.setdefault("vi", {}).update({
    "A link is safe only when its effective load is at or below both the global reactor limit and its local bus cap; exceeding either limit overloads it.": "Một liên kết chỉ an toàn khi tải hiệu dụng không vượt giới hạn lò phản ứng toàn cục lẫn bus cap cục bộ; vượt một trong hai ngưỡng sẽ gây quá tải.",
    "Effective load = displayed LOAD + surcharge only when PHASE matches the active phase; otherwise it is unchanged.": "Tải hiệu dụng = TẢI hiển thị + phụ tải cộng thêm chỉ khi PHA của liên kết trùng pha kích hoạt; nếu không thì giữ nguyên.",
    "Boundary rule: equality with either limit is safe; only a strictly greater effective load violates that limit.": "Quy tắc biên: tải hiệu dụng bằng một trong hai giới hạn vẫn an toàn; chỉ khi lớn hơn nghiêm ngặt mới vi phạm.",
    "Also show the raw load, phase surcharge and effective load.": "Đồng thời nêu tải gốc, phụ tải cộng thêm theo pha và tải hiệu dụng.",
    "First line must be exactly: LINK X IS OVERLOADED. Then explain the overloaded link's raw load, applicable phase surcharge, effective load, global limit and local bus cap, and why every other link satisfies both constraints. You may inspect the crystal controls to validate your diagnosis.": "Dòng đầu phải chính xác là: LINK X IS OVERLOADED. Sau đó giải thích tải gốc, phụ tải cộng thêm theo pha, tải hiệu dụng, giới hạn toàn cục và bus cap cục bộ của liên kết quá tải; đồng thời nêu vì sao các liên kết khác thỏa cả hai ràng buộc. Bạn có thể kiểm tra bộ điều khiển tinh thể để xác nhận kết luận.",
});
_PROMPT_COPY.setdefault("ja", {}).update({
    "A link is safe only when its effective load is at or below both the global reactor limit and its local bus cap; exceeding either limit overloads it.": "リンクは実効負荷がリアクター全体上限とローカルバス上限の両方以下の場合のみ安全です。どちらかを超えると過負荷になります。",
    "Effective load = displayed LOAD + surcharge only when PHASE matches the active phase; otherwise it is unchanged.": "実効負荷 = 表示負荷 + 位相加算負荷（リンク位相がアクティブ位相と一致する場合のみ）。一致しなければ加算しません。",
    "Boundary rule: equality with either limit is safe; only a strictly greater effective load violates that limit.": "境界ルール：実効負荷がいずれかの上限と等しい場合は安全です。厳密に超えた場合のみ違反です。",
    "Also show the raw load, phase surcharge and effective load.": "元の負荷、位相加算負荷、実効負荷も明記してください。",
    "First line must be exactly: LINK X IS OVERLOADED. Then explain the overloaded link's raw load, applicable phase surcharge, effective load, global limit and local bus cap, and why every other link satisfies both constraints. You may inspect the crystal controls to validate your diagnosis.": "1行目には正確に「LINK X IS OVERLOADED」と記入してください。過負荷リンクの元の負荷、該当する位相加算負荷、実効負荷、全体上限、ローカルバス上限、および他のリンクが両方の制約を満たす理由を説明してください。クリスタル操作を確認して診断を検証できます。",
});
_PROMPT_COPY.setdefault("zh-CN", {}).update({
    "A link is safe only when its effective load is at or below both the global reactor limit and its local bus cap; exceeding either limit overloads it.": "只有当链路有效负载同时不超过全局反应堆上限和本地母线容量时才安全；超过任一上限都会导致过载。",
    "Effective load = displayed LOAD + surcharge only when PHASE matches the active phase; otherwise it is unchanged.": "有效负载 = 显示负载 + 相位附加负载（仅当链路相位与当前相位一致时）；否则不变。",
    "Boundary rule: equality with either limit is safe; only a strictly greater effective load violates that limit.": "边界规则：有效负载等于任一上限仍然安全；只有严格超过上限才算违规。",
    "Also show the raw load, phase surcharge and effective load.": "同时列出原始负载、相位附加负载和有效负载。",
    "First line must be exactly: LINK X IS OVERLOADED. Then explain the overloaded link's raw load, applicable phase surcharge, effective load, global limit and local bus cap, and why every other link satisfies both constraints. You may inspect the crystal controls to validate your diagnosis.": "第一行必须准确填写：LINK X IS OVERLOADED。然后说明过载链路的原始负载、适用的相位附加负载、有效负载、全局上限和本地母线容量，并解释其他链路为何同时满足两项限制。你可以检查晶体控制装置来验证判断。",
});
_PROMPT_COPY.setdefault("hi", {}).update({
    "A link is safe only when its effective load is at or below both the global reactor limit and its local bus cap; exceeding either limit overloads it.": "लिंक तभी सुरक्षित है जब उसका प्रभावी लोड वैश्विक रिएक्टर सीमा और स्थानीय बस कैप—दोनों के बराबर या कम हो; किसी भी सीमा को पार करने पर ओवरलोड होगा।",
    "Effective load = displayed LOAD + surcharge only when PHASE matches the active phase; otherwise it is unchanged.": "प्रभावी लोड = दिखाया गया लोड + चरण अधिभार, केवल तभी जब लिंक का चरण सक्रिय चरण से मेल खाए; अन्यथा लोड अपरिवर्तित रहेगा।",
    "Boundary rule: equality with either limit is safe; only a strictly greater effective load violates that limit.": "सीमा नियम: प्रभावी लोड किसी भी सीमा के बराबर हो तो सुरक्षित है; केवल उससे अधिक होने पर उल्लंघन होगा।",
    "Also show the raw load, phase surcharge and effective load.": "साथ ही मूल लोड, चरण अधिभार और प्रभावी लोड भी बताएँ।",
    "First line must be exactly: LINK X IS OVERLOADED. Then explain the overloaded link's raw load, applicable phase surcharge, effective load, global limit and local bus cap, and why every other link satisfies both constraints. You may inspect the crystal controls to validate your diagnosis.": "पहली पंक्ति बिल्कुल यह होनी चाहिए: LINK X IS OVERLOADED। फिर ओवरलोड लिंक का मूल लोड, लागू चरण अधिभार, प्रभावी लोड, वैश्विक सीमा और स्थानीय बस कैप समझाएँ, और बताएँ कि बाकी सभी लिंक दोनों शर्तें क्यों पूरी करते हैं। जाँच की पुष्टि के लिए क्रिस्टल नियंत्रण देख सकते हैं।",
});
_PROMPT_COPY.setdefault("ko", {}).update({
    "A link is safe only when its effective load is at or below both the global reactor limit and its local bus cap; exceeding either limit overloads it.": "링크의 유효 부하가 전역 원자로 한도와 로컬 버스 용량 모두 이하일 때만 안전합니다. 어느 한도라도 초과하면 과부하입니다.",
    "Effective load = displayed LOAD + surcharge only when PHASE matches the active phase; otherwise it is unchanged.": "유효 부하 = 표시 부하 + 위상 추가 부하(링크 위상이 활성 위상과 일치할 때만 적용). 일치하지 않으면 그대로입니다.",
    "Boundary rule: equality with either limit is safe; only a strictly greater effective load violates that limit.": "경계 규칙: 유효 부하가 어느 한도와 같으면 안전합니다. 한도를 엄격히 초과할 때만 위반입니다.",
    "Also show the raw load, phase surcharge and effective load.": "기본 부하, 위상 추가 부하, 유효 부하도 함께 제시하세요.",
    "First line must be exactly: LINK X IS OVERLOADED. Then explain the overloaded link's raw load, applicable phase surcharge, effective load, global limit and local bus cap, and why every other link satisfies both constraints. You may inspect the crystal controls to validate your diagnosis.": "첫 줄은 정확히 LINK X IS OVERLOADED 여야 합니다. 과부하 링크의 기본 부하, 적용되는 위상 추가 부하, 유효 부하, 전역 한도와 로컬 버스 용량을 설명하고 다른 모든 링크가 두 제약을 만족하는 이유를 밝히세요. 진단을 확인하려면 크리스탈 제어를 살펴볼 수 있습니다.",
});

_RELATION_TEMPLATES = {
    "vi": "{left} xảy ra trước {right}",
    "ja": "{left} は {right} より前に発生",
    "zh-CN": "{left} 发生在 {right} 之前",
    "hi": "{left}, {right} से पहले घटित हुआ",
    "ko": "{left}는 {right}보다 먼저 발생",
}


_COMPACT_RULE_COPY = {
    "vi": {
        "Find the reversed claim. First line: E-XX occurred before E-YY. Prove the opposite with a continuous path; unconnected events have no fixed order.": "Tìm mệnh đề đảo chiều. Dòng đầu ghi: E-XX xảy ra trước E-YY. Chứng minh chiều ngược lại bằng một đường đi liên tục; sự kiện không nối với nhau không có thứ tự cố định.",
        "Give a brief path-based reason.": "Nêu ngắn gọn lý do dựa trên đường đi.",
        "DIFFICULTY: IMPOSSIBLE · REQUIRED PATH: PATH: E-XX > ... > E-XX": "CẤP BẤT KHẢ THI · ĐƯỜNG DẪN BẮT BUỘC: PATH: E-XX > ... > E-XX",
        "FRACTURE / DUAL-LIMIT ROUTING": "FRACTURE / ĐIỀU PHỐI HAI NGƯỠNG",
        "ACTIVE LINK TELEMETRY": "SỐ LIỆU TỪNG LIÊN KẾT",
        "Effective = LOAD + phase bonus only when phases match.": "Tải hiệu dụng = tải gốc + phụ tải pha chỉ khi pha trùng khớp.",
        "Effective load = LOAD.": "Tải hiệu dụng = tải gốc.",
        "Safe iff effective load ≤ reactor limit AND local bus cap; equality is safe.": "An toàn khi tải hiệu dụng ≤ giới hạn lò phản ứng VÀ bus cap cục bộ; bằng ngưỡng vẫn an toàn.",
        "Isolate the sole overload, connect every safe link, and align the node.": "Cô lập liên kết quá tải duy nhất, nối mọi liên kết an toàn và căn chỉnh nút.",
        "Submit LINK X IS OVERLOADED; justify raw/effective load and both limits.": "Nộp LINK X IS OVERLOADED; giải thích tải gốc/tải hiệu dụng và cả hai giới hạn.",
        "Give a brief reason.": "Nêu lý do ngắn gọn.",
        "IMPOSSIBLE: add AUDIT: A=load/bus; B=load/bus; ... and OVERLOAD: X.": "BẤT KHẢ THI: thêm AUDIT: A=load/bus; B=load/bus; ... và OVERLOAD: X.",
        "Reverse Vigenere first, then Caesar; submit the exact phrase.": "Đảo ngược Vigenère trước, sau đó Caesar; nộp chính xác cụm từ.",
        "IMPOSSIBLE: add ": "BẤT KHẢ THI: thêm ",
        "Match each intent to the adjusted response; plan all three turns and conserve energy.": "Ghép từng ý đồ với phản ứng đã điều chỉnh; lập kế hoạch đủ ba lượt và tiết kiệm năng lượng.",
    },
    "ja": {
        "Find the reversed claim. First line: E-XX occurred before E-YY. Prove the opposite with a continuous path; unconnected events have no fixed order.": "逆転した主張を特定してください。1行目は「E-XX は E-YY より前に発生」とし、連続経路で逆方向を証明してください。未接続のイベントに順序はありません。",
        "Give a brief path-based reason.": "経路に基づく理由を簡潔に示してください。",
        "DIFFICULTY: IMPOSSIBLE · REQUIRED PATH: PATH: E-XX > ... > E-XX": "難易度：不可能 · 必須経路：PATH: E-XX > ... > E-XX",
        "FRACTURE / DUAL-LIMIT ROUTING": "フラクチャー / 二重上限エネルギー経路",
        "ACTIVE LINK TELEMETRY": "各リンクの計測値",
        "Effective = LOAD + phase bonus only when phases match.": "実効負荷 = 元の負荷 + 位相が一致する場合のみ位相加算値。",
        "Effective load = LOAD.": "実効負荷 = 元の負荷。",
        "Safe iff effective load ≤ reactor limit AND local bus cap; equality is safe.": "実効負荷がリアクター上限とローカルバス上限の両方以下なら安全です。上限と等しい場合も安全です。",
        "Isolate the sole overload, connect every safe link, and align the node.": "唯一の過負荷リンクを隔離し、安全なリンクをすべて接続してノードを調整してください。",
        "Submit LINK X IS OVERLOADED; justify raw/effective load and both limits.": "LINK X IS OVERLOADED を提出し、元の負荷・実効負荷・両方の上限を説明してください。",
        "Give a brief reason.": "理由を簡潔に述べてください。",
        "IMPOSSIBLE: add AUDIT: A=load/bus; B=load/bus; ... and OVERLOAD: X.": "不可能：AUDIT: A=load/bus; B=load/bus; ... と OVERLOAD: X を追加してください。",
        "Reverse Vigenere first, then Caesar; submit the exact phrase.": "最初にヴィジュネルを逆変換し、次にシーザーを戻して、正確な語句を提出してください。",
        "IMPOSSIBLE: add ": "不可能：追加：",
        "Match each intent to the adjusted response; plan all three turns and conserve energy.": "各インテントを調整後の対応に結び付け、3ターンすべてを計画してエネルギーを節約してください。",
    },
    "zh-CN": {
        "Find the reversed claim. First line: E-XX occurred before E-YY. Prove the opposite with a continuous path; unconnected events have no fixed order.": "找出方向颠倒的命题。第一行写“E-XX 发生在 E-YY 之前”，并用连续路径证明相反方向；未连接的事件没有固定顺序。",
        "Give a brief path-based reason.": "简要说明路径依据。",
        "DIFFICULTY: IMPOSSIBLE · REQUIRED PATH: PATH: E-XX > ... > E-XX": "难度：不可能 · 必需路径：PATH: E-XX > ... > E-XX",
        "FRACTURE / DUAL-LIMIT ROUTING": "FRACTURE / 双重阈值路由",
        "ACTIVE LINK TELEMETRY": "各链路遥测数据",
        "Effective = LOAD + phase bonus only when phases match.": "有效负载 = 原始负载 + 仅在相位匹配时增加的相位负载。",
        "Effective load = LOAD.": "有效负载 = 原始负载。",
        "Safe iff effective load ≤ reactor limit AND local bus cap; equality is safe.": "仅当有效负载同时不超过反应堆上限和本地母线容量时才安全；等于上限仍安全。",
        "Isolate the sole overload, connect every safe link, and align the node.": "隔离唯一过载链路，连接所有安全链路，并校准节点。",
        "Submit LINK X IS OVERLOADED; justify raw/effective load and both limits.": "提交 LINK X IS OVERLOADED，并说明原始负载、有效负载及两个上限。",
        "Give a brief reason.": "简要说明理由。",
        "IMPOSSIBLE: add AUDIT: A=load/bus; B=load/bus; ... and OVERLOAD: X.": "不可能：补充 AUDIT: A=load/bus; B=load/bus; ... 和 OVERLOAD: X。",
        "Reverse Vigenere first, then Caesar; submit the exact phrase.": "先逆转维吉尼亚层，再撤销凯撒位移；提交准确短语。",
        "IMPOSSIBLE: add ": "不可能：添加：",
        "Match each intent to the adjusted response; plan all three turns and conserve energy.": "将每个意图与调整后的应对匹配，规划全部三回合并节省能量。",
    },
    "hi": {
        "Find the reversed claim. First line: E-XX occurred before E-YY. Prove the opposite with a continuous path; unconnected events have no fixed order.": "उलटे दावे को पहचानें। पहली पंक्ति में लिखें: E-XX, E-YY से पहले घटित हुआ। सतत मार्ग से विपरीत दिशा सिद्ध करें; असंबद्ध घटनाओं का निश्चित क्रम नहीं होता।",
        "Give a brief path-based reason.": "मार्ग के आधार पर संक्षिप्त कारण दें।",
        "DIFFICULTY: IMPOSSIBLE · REQUIRED PATH: PATH: E-XX > ... > E-XX": "कठिनाई: असंभव · आवश्यक मार्ग: PATH: E-XX > ... > E-XX",
        "FRACTURE / DUAL-LIMIT ROUTING": "FRACTURE / दोहरी सीमा रूटिंग",
        "ACTIVE LINK TELEMETRY": "हर लिंक का टेलीमेट्री डेटा",
        "Effective = LOAD + phase bonus only when phases match.": "प्रभावी लोड = मूल लोड + केवल समान चरण होने पर चरण अधिभार।",
        "Effective load = LOAD.": "प्रभावी लोड = मूल लोड।",
        "Safe iff effective load ≤ reactor limit AND local bus cap; equality is safe.": "सुरक्षित तभी जब प्रभावी लोड रिएक्टर सीमा और स्थानीय बस कैप दोनों से अधिक न हो; बराबर होना सुरक्षित है।",
        "Isolate the sole overload, connect every safe link, and align the node.": "एकमात्र ओवरलोड लिंक अलग करें, सभी सुरक्षित लिंक जोड़ें और नोड संरेखित करें।",
        "Submit LINK X IS OVERLOADED; justify raw/effective load and both limits.": "LINK X IS OVERLOADED जमा करें; मूल/प्रभावी लोड और दोनों सीमाओं का कारण दें।",
        "Give a brief reason.": "संक्षिप्त कारण दें।",
        "IMPOSSIBLE: add AUDIT: A=load/bus; B=load/bus; ... and OVERLOAD: X.": "असंभव: AUDIT: A=load/bus; B=load/bus; ... और OVERLOAD: X जोड़ें।",
        "Reverse Vigenere first, then Caesar; submit the exact phrase.": "पहले Vigenere उलटें, फिर Caesar हटाएँ; सटीक वाक्यांश जमा करें।",
        "IMPOSSIBLE: add ": "असंभव: जोड़ें: ",
        "Match each intent to the adjusted response; plan all three turns and conserve energy.": "हर इरादे को संशोधित प्रतिक्रिया से मिलाएँ; तीनों चालों की योजना बनाएँ और ऊर्जा बचाएँ।",
    },
    "ko": {
        "Find the reversed claim. First line: E-XX occurred before E-YY. Prove the opposite with a continuous path; unconnected events have no fixed order.": "방향이 뒤집힌 주장을 찾으세요. 첫 줄에는 E-XX는 E-YY보다 먼저 발생이라고 쓰고 연속 경로로 반대 방향을 증명하세요. 연결되지 않은 사건에는 고정 순서가 없습니다.",
        "Give a brief path-based reason.": "경로를 근거로 간단히 설명하세요.",
        "DIFFICULTY: IMPOSSIBLE · REQUIRED PATH: PATH: E-XX > ... > E-XX": "난이도: 불가능 · 필수 경로: PATH: E-XX > ... > E-XX",
        "FRACTURE / DUAL-LIMIT ROUTING": "프랙처 / 이중 한도 라우팅",
        "ACTIVE LINK TELEMETRY": "링크별 계측 데이터",
        "Effective = LOAD + phase bonus only when phases match.": "유효 부하 = 기본 부하 + 위상이 일치할 때만 위상 추가 부하.",
        "Effective load = LOAD.": "유효 부하 = 기본 부하.",
        "Safe iff effective load ≤ reactor limit AND local bus cap; equality is safe.": "유효 부하가 원자로 한도와 로컬 버스 용량 모두 이하일 때만 안전하며, 한도와 같아도 안전합니다.",
        "Isolate the sole overload, connect every safe link, and align the node.": "유일한 과부하 링크를 격리하고 모든 안전 링크를 연결한 뒤 노드를 정렬하세요.",
        "Submit LINK X IS OVERLOADED; justify raw/effective load and both limits.": "LINK X IS OVERLOADED를 제출하고 원래/유효 부하와 두 한도를 설명하세요.",
        "Give a brief reason.": "간단히 이유를 설명하세요.",
        "IMPOSSIBLE: add AUDIT: A=load/bus; B=load/bus; ... and OVERLOAD: X.": "불가능: AUDIT: A=load/bus; B=load/bus; ... 및 OVERLOAD: X를 추가하세요.",
        "Reverse Vigenere first, then Caesar; submit the exact phrase.": "먼저 비제네르를 역변환한 다음 카이사르를 되돌리고 정확한 문구를 제출하세요.",
        "IMPOSSIBLE: add ": "불가능: 추가: ",
        "Match each intent to the adjusted response; plan all three turns and conserve energy.": "각 의도를 조정된 대응과 연결하고 세 턴을 모두 계획해 에너지를 아끼세요.",
    },
}


_FRACTURE_INITIATE_COPY = {
    "vi": {
        "FRACTURE / SINGLE-LIMIT SCAN": "FRACTURE / QUÉT MỘT NGƯỠNG",
        "INITIATE RULE: every BUS CAP equals the reactor limit; compare LOAD with that one limit. Equality is safe.": "LUẬT INITIATE: mọi BUS CAP bằng giới hạn lò phản ứng; chỉ cần so LOAD với ngưỡng đó. Bằng ngưỡng vẫn an toàn.",
        "Find the one link whose LOAD is above the reactor limit. Answer with its ID only.": "Tìm liên kết duy nhất có LOAD vượt giới hạn lò phản ứng. Chỉ trả lời mã liên kết.",
        "Find how many links have LOAD at or below the reactor limit. Enter the count only.": "Đếm số liên kết có LOAD không vượt giới hạn lò phản ứng. Chỉ nhập số lượng.",
        "PROBE LINK:": "LIÊN KẾT KIỂM TRA:",
        "Identify the boundary link whose LOAD equals the reactor limit. Start with the boundary LINK ID, then name the overloaded LINK ID and explain why equality is safe.": "Xác định liên kết có LOAD bằng giới hạn lò phản ứng. Bắt đầu bằng mã LINK ở ngưỡng, sau đó nêu mã LINK quá tải và giải thích vì sao bằng ngưỡng vẫn an toàn.",
        "Check the marked link only. Is it SAFE or OVERLOADED? Answer with one word.": "Chỉ kiểm tra liên kết được đánh dấu. Nó AN TOÀN hay QUÁ TẢI? Chỉ trả lời một từ.",
        "Count the links whose effective LOAD is at or below both their local BUS CAP and the global reactor limit. Enter the count only.": "Đếm các liên kết có LOAD hiệu dụng không vượt cả BUS CAP cục bộ lẫn giới hạn lò phản ứng. Chỉ nhập số lượng.",
        "Which limit causes the overload? 1 = local BUS CAP; 2 = global REACTOR LIMIT. Answer 1 or 2.": "Giới hạn nào gây quá tải? 1 = BUS CAP cục bộ; 2 = giới hạn lò phản ứng toàn cục. Trả lời 1 hoặc 2.",
        "Start your diagnosis with the overloaded LINK ID, then state OPTION 1 or OPTION 2 and explain why that limit is binding.": "Bắt đầu phần chẩn đoán bằng mã LINK quá tải, ghi OPTION 1 hoặc OPTION 2, rồi giải thích vì sao giới hạn đó là nguyên nhân.",
        "Use the controls to isolate the sole overload, connect every safe link and align the node.": "Dùng các nút điều khiển để cô lập liên kết quá tải duy nhất, nối mọi liên kết an toàn và căn chỉnh nút.",
        "Find the one link whose LOAD equals the reactor limit. Answer with its ID only.": "Tìm liên kết duy nhất có LOAD bằng đúng giới hạn lò phản ứng. Chỉ trả lời mã liên kết.",
    },
    "ja": {
        "FRACTURE / SINGLE-LIMIT SCAN": "フラクチャー / 単一上限スキャン",
        "INITIATE RULE: every BUS CAP equals the reactor limit; compare LOAD with that one limit. Equality is safe.": "INITIATEルール：すべてのBUS CAPはリアクター上限と同じです。その上限だけをLOADと比較してください。上限と同じ値は安全です。",
        "Find the one link whose LOAD is above the reactor limit. Answer with its ID only.": "LOADがリアクター上限を超える唯一のリンクを見つけ、リンクIDだけを答えてください。",
        "Find how many links have LOAD at or below the reactor limit. Enter the count only.": "LOADがリアクター上限以下のリンク数を数え、数だけを入力してください。",
        "PROBE LINK:": "プローブリンク：",
        "Identify the boundary link whose LOAD equals the reactor limit. Start with the boundary LINK ID, then name the overloaded LINK ID and explain why equality is safe.": "LOADがリアクター上限と等しい境界リンクを特定してください。境界LINK IDから書き始め、過負荷LINK IDを示し、等しい場合に安全な理由を説明してください。",
        "Check the marked link only. Is it SAFE or OVERLOADED? Answer with one word.": "マークされたリンクだけを確認してください。安全ですか、過負荷ですか？一語で答えてください。",
        "Count the links whose effective LOAD is at or below both their local BUS CAP and the global reactor limit. Enter the count only.": "実効LOADが各リンクのBUS CAPとリアクター上限の両方以下であるリンク数を数え、数だけを入力してください。",
        "Which limit causes the overload? 1 = local BUS CAP; 2 = global REACTOR LIMIT. Answer 1 or 2.": "過負荷の原因となる上限はどれですか？ 1 = ローカルBUS CAP、2 = グローバルリアクター上限。1または2で答えてください。",
        "Start your diagnosis with the overloaded LINK ID, then state OPTION 1 or OPTION 2 and explain why that limit is binding.": "診断の最初の行に過負荷のLINK IDを書き、OPTION 1またはOPTION 2を示して、その上限が原因である理由を説明してください。",
        "Use the controls to isolate the sole overload, connect every safe link and align the node.": "操作ボタンで唯一の過負荷リンクを隔離し、安全なリンクをすべて接続してノードを調整してください。",
        "Find the one link whose LOAD equals the reactor limit. Answer with its ID only.": "LOADがリアクター上限と等しい唯一のリンクを見つけ、リンクIDだけを答えてください。",
    },
    "zh-CN": {
        "FRACTURE / SINGLE-LIMIT SCAN": "FRACTURE / 单一阈值扫描",
        "INITIATE RULE: every BUS CAP equals the reactor limit; compare LOAD with that one limit. Equality is safe.": "INITIATE规则：所有BUS CAP都等于反应堆上限；只需将LOAD与该上限比较。等于上限仍然安全。",
        "Find the one link whose LOAD is above the reactor limit. Answer with its ID only.": "找出LOAD高于反应堆上限的唯一链路，只填写链路编号。",
        "Find how many links have LOAD at or below the reactor limit. Enter the count only.": "统计LOAD不超过反应堆上限的链路数量，只填写数字。",
        "PROBE LINK:": "探测链路：",
        "Identify the boundary link whose LOAD equals the reactor limit. Start with the boundary LINK ID, then name the overloaded LINK ID and explain why equality is safe.": "找出LOAD恰好等于反应堆上限的边界链路。先写出边界LINK编号，再写出过载LINK编号，并说明为何等于上限仍然安全。",
        "Check the marked link only. Is it SAFE or OVERLOADED? Answer with one word.": "只检查标记的链路。它是安全还是过载？只回答一个词。",
        "Count the links whose effective LOAD is at or below both their local BUS CAP and the global reactor limit. Enter the count only.": "统计有效LOAD同时不超过本地BUS CAP和反应堆上限的链路数量，只填写数字。",
        "Which limit causes the overload? 1 = local BUS CAP; 2 = global REACTOR LIMIT. Answer 1 or 2.": "哪个限制导致过载？1 = 本地BUS CAP；2 = 全局反应堆上限。回答1或2。",
        "Start your diagnosis with the overloaded LINK ID, then state OPTION 1 or OPTION 2 and explain why that limit is binding.": "先在诊断第一行写出过载链路编号，再写明OPTION 1或OPTION 2，并解释为什么该限制是过载原因。",
        "Use the controls to isolate the sole overload, connect every safe link and align the node.": "使用控制按钮隔离唯一过载链路，连接所有安全链路并校准节点。",
        "Find the one link whose LOAD equals the reactor limit. Answer with its ID only.": "找出LOAD恰好等于反应堆上限的唯一链路，只填写链路编号。",
    },
    "hi": {
        "FRACTURE / SINGLE-LIMIT SCAN": "FRACTURE / एकल-सीमा जाँच",
        "INITIATE RULE: every BUS CAP equals the reactor limit; compare LOAD with that one limit. Equality is safe.": "INITIATE नियम: हर BUS CAP रिएक्टर सीमा के बराबर है; केवल LOAD की तुलना उसी सीमा से करें। बराबर होना सुरक्षित है।",
        "Find the one link whose LOAD is above the reactor limit. Answer with its ID only.": "वह एकमात्र लिंक खोजें जिसका LOAD रिएक्टर सीमा से अधिक है। केवल उसका ID लिखें।",
        "Find how many links have LOAD at or below the reactor limit. Enter the count only.": "उन लिंक की संख्या गिनें जिनका LOAD रिएक्टर सीमा से अधिक नहीं है। केवल संख्या लिखें।",
        "PROBE LINK:": "जाँच लिंक:",
        "Identify the boundary link whose LOAD equals the reactor limit. Start with the boundary LINK ID, then name the overloaded LINK ID and explain why equality is safe.": "उस सीमा लिंक की पहचान करें जिसका LOAD रिएक्टर सीमा के बराबर है। पहले सीमा LINK ID लिखें, फिर ओवरलोड LINK ID बताएं और समझाएँ कि बराबरी सुरक्षित क्यों है।",
        "Check the marked link only. Is it SAFE or OVERLOADED? Answer with one word.": "केवल चिह्नित लिंक जाँचें। क्या यह सुरक्षित है या ओवरलोड है? एक शब्द में उत्तर दें।",
        "Count the links whose effective LOAD is at or below both their local BUS CAP and the global reactor limit. Enter the count only.": "उन लिंक की संख्या गिनें जिनका प्रभावी LOAD स्थानीय BUS CAP और रिएक्टर सीमा दोनों से अधिक नहीं है। केवल संख्या लिखें।",
        "Which limit causes the overload? 1 = local BUS CAP; 2 = global REACTOR LIMIT. Answer 1 or 2.": "ओवरलोड किस सीमा के कारण है? 1 = स्थानीय BUS CAP; 2 = वैश्विक रिएक्टर सीमा। 1 या 2 लिखें।",
        "Start your diagnosis with the overloaded LINK ID, then state OPTION 1 or OPTION 2 and explain why that limit is binding.": "निदान की पहली पंक्ति में ओवरलोड LINK ID लिखें, फिर OPTION 1 या OPTION 2 बताकर समझाएँ कि वही सीमा कारण क्यों है。",
        "Use the controls to isolate the sole overload, connect every safe link and align the node.": "नियंत्रणों से एकमात्र ओवरलोड लिंक अलग करें, सभी सुरक्षित लिंक जोड़ें और नोड संरेखित करें।",
        "Find the one link whose LOAD equals the reactor limit. Answer with its ID only.": "वह एकमात्र लिंक खोजें जिसका LOAD रिएक्टर सीमा के बिल्कुल बराबर है। केवल उसका ID लिखें।",
    },
    "ko": {
        "FRACTURE / SINGLE-LIMIT SCAN": "프랙처 / 단일 한도 검사",
        "INITIATE RULE: every BUS CAP equals the reactor limit; compare LOAD with that one limit. Equality is safe.": "INITIATE 규칙: 모든 BUS CAP은 원자로 한도와 같습니다. LOAD를 그 한도 하나와 비교하세요. 한도와 같으면 안전합니다.",
        "Find the one link whose LOAD is above the reactor limit. Answer with its ID only.": "LOAD가 원자로 한도를 초과하는 링크 하나를 찾고 링크 ID만 입력하세요.",
        "Find how many links have LOAD at or below the reactor limit. Enter the count only.": "LOAD가 원자로 한도 이하인 링크 수를 세고 숫자만 입력하세요.",
        "PROBE LINK:": "검사 링크:",
        "Identify the boundary link whose LOAD equals the reactor limit. Start with the boundary LINK ID, then name the overloaded LINK ID and explain why equality is safe.": "LOAD가 원자로 한도와 같은 경계 링크를 찾으세요. 경계 LINK ID를 먼저 쓰고 과부하 LINK ID를 적은 뒤 한도와 같아도 안전한 이유를 설명하세요.",
        "Check the marked link only. Is it SAFE or OVERLOADED? Answer with one word.": "표시된 링크만 확인하세요. 안전한가요, 과부하인가요? 한 단어로 답하세요.",
        "Count the links whose effective LOAD is at or below both their local BUS CAP and the global reactor limit. Enter the count only.": "유효 LOAD가 각 링크의 BUS CAP과 원자로 한도 모두 이하인 링크 수를 세고 숫자만 입력하세요.",
        "Which limit causes the overload? 1 = local BUS CAP; 2 = global REACTOR LIMIT. Answer 1 or 2.": "과부하를 일으키는 한도는 무엇인가요? 1 = 로컬 BUS CAP, 2 = 전역 원자로 한도. 1 또는 2로 답하세요.",
        "Start your diagnosis with the overloaded LINK ID, then state OPTION 1 or OPTION 2 and explain why that limit is binding.": "진단 첫 줄에 과부하 LINK ID를 적고 OPTION 1 또는 OPTION 2를 명시한 뒤 해당 한도가 원인인 이유를 설명하세요.",
        "Use the controls to isolate the sole overload, connect every safe link and align the node.": "컨트롤로 유일한 과부하 링크를 격리하고 모든 안전 링크를 연결한 뒤 노드를 정렬하세요.",
        "Find the one link whose LOAD equals the reactor limit. Answer with its ID only.": "LOAD가 원자로 한도와 정확히 같은 링크 하나를 찾고 링크 ID만 입력하세요.",
    },
    "es": {
        "FRACTURE / SINGLE-LIMIT SCAN": "FRACTURE / ESCANEO DE LÍMITE ÚNICO",
        "INITIATE RULE: every BUS CAP equals the reactor limit; compare LOAD with that one limit. Equality is safe.": "REGLA INITIATE: cada BUS CAP equivale al límite del reactor; compara LOAD solo con ese límite. La igualdad es segura.",
        "Find the one link whose LOAD is above the reactor limit. Answer with its ID only.": "Encuentra el único enlace cuyo LOAD supera el límite del reactor. Responde solo con su ID.",
        "Find how many links have LOAD at or below the reactor limit. Enter the count only.": "Cuenta los enlaces cuyo LOAD no supera el límite del reactor. Introduce solo la cantidad.",
        "PROBE LINK:": "ENLACE DE PRUEBA:",
        "Identify the boundary link whose LOAD equals the reactor limit. Start with the boundary LINK ID, then name the overloaded LINK ID and explain why equality is safe.": "Identifica el enlace cuyo LOAD es igual al límite del reactor. Empieza con el ID del LINK límite, luego indica el ID del LINK sobrecargado y explica por qué la igualdad es segura.",
        "Check the marked link only. Is it SAFE or OVERLOADED? Answer with one word.": "Revisa solo el enlace marcado. ¿Está SEGURO o SOBRECARGADO? Responde con una palabra.",
        "Count the links whose effective LOAD is at or below both their local BUS CAP and the global reactor limit. Enter the count only.": "Cuenta los enlaces cuyo LOAD efectivo no supera ni su BUS CAP local ni el límite global del reactor. Introduce solo la cantidad.",
        "Which limit causes the overload? 1 = local BUS CAP; 2 = global REACTOR LIMIT. Answer 1 or 2.": "¿Qué límite causa la sobrecarga? 1 = BUS CAP local; 2 = límite global del reactor. Responde 1 o 2.",
        "Start your diagnosis with the overloaded LINK ID, then state OPTION 1 or OPTION 2 and explain why that limit is binding.": "Comienza el diagnóstico con el ID del LINK sobrecargado, indica OPTION 1 u OPTION 2 y explica por qué ese límite es la causa.",
        "Use the controls to isolate the sole overload, connect every safe link and align the node.": "Usa los controles para aislar el único enlace sobrecargado, conectar todos los enlaces seguros y alinear el nodo.",
        "Find the one link whose LOAD equals the reactor limit. Answer with its ID only.": "Encuentra el único enlace cuyo LOAD es exactamente igual al límite del reactor. Responde solo con su ID.",
    },
    "fr": {
        "FRACTURE / SINGLE-LIMIT SCAN": "FRACTURE / ANALYSE À LIMITE UNIQUE",
        "INITIATE RULE: every BUS CAP equals the reactor limit; compare LOAD with that one limit. Equality is safe.": "RÈGLE INITIATE : chaque BUS CAP est égal à la limite du réacteur ; comparez LOAD à cette seule limite. L’égalité est sûre.",
        "Find the one link whose LOAD is above the reactor limit. Answer with its ID only.": "Trouvez la seule liaison dont LOAD dépasse la limite du réacteur. Répondez uniquement avec son identifiant.",
        "Find how many links have LOAD at or below the reactor limit. Enter the count only.": "Comptez les liaisons dont LOAD ne dépasse pas la limite du réacteur. Saisissez uniquement le nombre.",
        "PROBE LINK:": "LIAISON TEST :",
        "Identify the boundary link whose LOAD equals the reactor limit. Start with the boundary LINK ID, then name the overloaded LINK ID and explain why equality is safe.": "Identifiez la liaison dont LOAD est égal à la limite du réacteur. Commencez par l’ID du LINK à la limite, puis indiquez le LINK en surcharge et expliquez pourquoi l’égalité est sûre.",
        "Check the marked link only. Is it SAFE or OVERLOADED? Answer with one word.": "Vérifiez uniquement la liaison marquée. Est-elle SÛRE ou EN SURCHARGE ? Répondez en un mot.",
        "Count the links whose effective LOAD is at or below both their local BUS CAP and the global reactor limit. Enter the count only.": "Comptez les liaisons dont LOAD effectif ne dépasse ni leur BUS CAP local ni la limite globale du réacteur. Saisissez uniquement le nombre.",
        "Which limit causes the overload? 1 = local BUS CAP; 2 = global REACTOR LIMIT. Answer 1 or 2.": "Quelle limite provoque la surcharge ? 1 = BUS CAP local ; 2 = limite globale du réacteur. Répondez 1 ou 2.",
        "Start your diagnosis with the overloaded LINK ID, then state OPTION 1 or OPTION 2 and explain why that limit is binding.": "Commencez le diagnostic par l’identifiant du LINK en surcharge, indiquez OPTION 1 ou OPTION 2 et expliquez pourquoi cette limite est en cause.",
        "Use the controls to isolate the sole overload, connect every safe link and align the node.": "Utilisez les commandes pour isoler l’unique liaison en surcharge, connecter toutes les liaisons sûres et aligner le nœud.",
        "Find the one link whose LOAD equals the reactor limit. Answer with its ID only.": "Trouvez la seule liaison dont LOAD est exactement égal à la limite du réacteur. Répondez uniquement avec son identifiant.",
    },
    "de": {
        "FRACTURE / SINGLE-LIMIT SCAN": "FRACTURE / PRÜFUNG EINES GRENZWERTS",
        "INITIATE RULE: every BUS CAP equals the reactor limit; compare LOAD with that one limit. Equality is safe.": "INITIATE-REGEL: Jeder BUS CAP entspricht der Reaktorgrenze; vergleiche LOAD nur mit diesem Grenzwert. Gleichheit ist sicher.",
        "Find the one link whose LOAD is above the reactor limit. Answer with its ID only.": "Finde die einzige Verbindung, deren LOAD über der Reaktorgrenze liegt. Gib nur ihre ID an.",
        "Find how many links have LOAD at or below the reactor limit. Enter the count only.": "Zähle die Verbindungen, deren LOAD die Reaktorgrenze nicht überschreitet. Gib nur die Anzahl ein.",
        "PROBE LINK:": "PRÜFVERBINDUNG:",
        "Identify the boundary link whose LOAD equals the reactor limit. Start with the boundary LINK ID, then name the overloaded LINK ID and explain why equality is safe.": "Finde die Verbindung, deren LOAD der Reaktorgrenze entspricht. Beginne mit der Grenzwert-LINK-ID, nenne dann die überlastete LINK-ID und erkläre, warum Gleichheit sicher ist.",
        "Check the marked link only. Is it SAFE or OVERLOADED? Answer with one word.": "Prüfe nur die markierte Verbindung. Ist sie SICHER oder ÜBERLASTET? Antworte mit einem Wort.",
        "Count the links whose effective LOAD is at or below both their local BUS CAP and the global reactor limit. Enter the count only.": "Zähle die Verbindungen, deren effektive LOAD weder ihre lokale BUS CAP noch die globale Reaktorgrenze überschreitet. Gib nur die Anzahl ein.",
        "Which limit causes the overload? 1 = local BUS CAP; 2 = global REACTOR LIMIT. Answer 1 or 2.": "Welche Grenze verursacht die Überlastung? 1 = lokale BUS CAP; 2 = globale Reaktorgrenze. Antworte mit 1 oder 2.",
        "Start your diagnosis with the overloaded LINK ID, then state OPTION 1 or OPTION 2 and explain why that limit is binding.": "Beginne die Diagnose mit der ID der überlasteten LINK-Verbindung, nenne OPTION 1 oder OPTION 2 und erkläre, warum diese Grenze ausschlaggebend ist.",
        "Use the controls to isolate the sole overload, connect every safe link and align the node.": "Nutze die Steuerelemente, um die einzige überlastete Verbindung zu isolieren, alle sicheren Verbindungen herzustellen und den Knoten auszurichten.",
        "Find the one link whose LOAD equals the reactor limit. Answer with its ID only.": "Finde die einzige Verbindung, deren LOAD genau der Reaktorgrenze entspricht. Gib nur ihre ID an.",
    },
}
for _locale, _copy in _FRACTURE_INITIATE_COPY.items():
    _COMPACT_RULE_COPY.setdefault(_locale, {}).update(_copy)


_CIPHER_ALIGNMENT_RECOVERY_COPY = {
    "vi": "KHÔI PHỤC VỊ TRÍ KHÓA: vị trí bắt đầu đã bị ẩn. Dùng phép dịch Caesar và gợi ý bản rõ đã biết để suy ra vị trí; khóa lặp chỉ tiến qua các chữ cái.",
    "ja": "鍵位置の復元：開始位置は隠されています。指定されたシーザーシフトと既知平文の手掛かりから位置を推定してください。繰り返し鍵は文字上でのみ進みます。",
    "zh-CN": "密钥对齐推断：起始位置已隐藏。结合给出的凯撒位移和已知明文线索推断起始位置；循环密钥只在字母处前进。",
    "hi": "कुंजी संरेखण पुनर्प्राप्ति: शुरुआती स्थान छिपा है। दिए गए Caesar shift और ज्ञात-पाठ संकेत से स्थान निकालें; दोहराई जाने वाली कुंजी केवल अक्षरों पर आगे बढ़ती है।",
    "ko": "키 정렬 복구: 시작 위치가 숨겨져 있습니다. 제시된 카이사르 이동과 알려진 평문 단서로 위치를 추론하세요. 반복 키는 문자에서만 진행됩니다.",
    "es": "RECUPERACIÓN DE ALINEACIÓN: la posición inicial está oculta. Dedúcela con el desplazamiento César indicado y la pista de texto conocido; la clave avanza solo en las letras.",
    "fr": "RECONSTITUTION DE L’ALIGNEMENT : la position de départ est masquée. Déduisez-la avec le décalage César indiqué et l’indice en clair connu ; la clé avance uniquement sur les lettres.",
    "de": "SCHLÜSSELPOSITION ERMITTELN: Die Startposition ist verborgen. Leite sie aus der angegebenen Caesar-Verschiebung und dem Klartext-Hinweis ab; der wiederholte Schlüssel rückt nur bei Buchstaben weiter.",
}
for _locale, _translation in _CIPHER_ALIGNMENT_RECOVERY_COPY.items():
    _COMPACT_RULE_COPY.setdefault(_locale, {})[
        "ALIGNMENT RECOVERY: the starting key position is hidden. Use the stated Caesar shift and this known-plaintext crib to infer it; the repeating key advances on letters only."
    ] = _translation


_CIPHER_ROUTE_RECOVERY_COPY = {
    "vi": {
        "ROUTE RECOVERY: a rail-fence transposition was applied last.": "KHÔI PHỤC TUYẾN: phép hoán vị hàng rào được áp dụng cuối cùng.",
        "Test 2-, 3-, and 4-rail routes; only one restores the crib.": "Thử các tuyến 2, 3 và 4 hàng; chỉ một tuyến khôi phục đúng đoạn mẫu.",
        "Reverse the route before the other cipher layers.": "Đảo ngược tuyến trước các lớp mã hóa còn lại.",
    },
    "ja": {
        "ROUTE RECOVERY: a rail-fence transposition was applied last.": "ルート復元：レールフェンス転置が最後に適用されています。",
        "Test 2-, 3-, and 4-rail routes; only one restores the crib.": "2・3・4段のルートを試し、手掛かりを復元できるものを選んでください。",
        "Reverse the route before the other cipher layers.": "他の暗号層を解く前にルート転置を戻してください。",
    },
    "zh-CN": {
        "ROUTE RECOVERY: a rail-fence transposition was applied last.": "路线恢复：栅栏式换位最后执行。",
        "Test 2-, 3-, and 4-rail routes; only one restores the crib.": "尝试2、3、4轨路线，只有一种能还原提示片段。",
        "Reverse the route before the other cipher layers.": "先还原路线换位，再处理其他密码层。",
    },
    "hi": {
        "ROUTE RECOVERY: a rail-fence transposition was applied last.": "रूट पुनर्प्राप्ति: रेल-फेंस ट्रांसपोज़िशन सबसे अंत में लागू किया गया।",
        "Test 2-, 3-, and 4-rail routes; only one restores the crib.": "2, 3 और 4-रेल मार्ग आज़माएँ; केवल एक संकेतांश को सही लौटाता है।",
        "Reverse the route before the other cipher layers.": "अन्य सिफर परतों से पहले मार्ग को उलटें।",
    },
    "ko": {
        "ROUTE RECOVERY: a rail-fence transposition was applied last.": "경로 복원: 레일 펜스 전치가 마지막에 적용되었습니다.",
        "Test 2-, 3-, and 4-rail routes; only one restores the crib.": "2·3·4레일 경로를 시험해 단서를 복원하는 하나를 찾으세요.",
        "Reverse the route before the other cipher layers.": "다른 암호 계층을 풀기 전에 경로 전치를 되돌리세요.",
    },
    "es": {
        "ROUTE RECOVERY: a rail-fence transposition was applied last.": "RECUPERACIÓN DE RUTA: la transposición de valla se aplicó al final.",
        "Test 2-, 3-, and 4-rail routes; only one restores the crib.": "Prueba rutas de 2, 3 y 4 raíles; solo una restaura la pista.",
        "Reverse the route before the other cipher layers.": "Invierte la ruta antes de resolver las demás capas del cifrado.",
    },
    "fr": {
        "ROUTE RECOVERY: a rail-fence transposition was applied last.": "RÉCUPÉRATION DE PARCOURS : la transposition en clôture a été appliquée en dernier.",
        "Test 2-, 3-, and 4-rail routes; only one restores the crib.": "Testez les parcours à 2, 3 et 4 rails ; un seul restaure l’indice.",
        "Reverse the route before the other cipher layers.": "Inversez le parcours avant de résoudre les autres couches du chiffrement.",
    },
    "de": {
        "ROUTE RECOVERY: a rail-fence transposition was applied last.": "ROUTENWIEDERHERSTELLUNG: Die Rail-Fence-Transposition wurde zuletzt angewendet.",
        "Test 2-, 3-, and 4-rail routes; only one restores the crib.": "Prüfe Routen mit 2, 3 und 4 Schienen; nur eine stellt den Hinweis wieder her.",
        "Reverse the route before the other cipher layers.": "Kehre die Route vor den anderen Chiffrierschichten um.",
    },
}
for _locale, _copy in _CIPHER_ROUTE_RECOVERY_COPY.items():
    _COMPACT_RULE_COPY.setdefault(_locale, {}).update(_copy)


_RAID_INITIATE_COPY = {
    "vi": {
        "Choose the doctrine response for each intent; two correct strikes can end this easy phase early.": "Chọn phản ứng theo chiến thuật cho từng ý đồ; hai đòn đánh chính xác có thể kết thúc pha này sớm.",
    },
    "ja": {
        "Choose the doctrine response for each intent; two correct strikes can end this easy phase early.": "各意図に戦術どおり対応してください。正しい攻撃を2回決めれば、この簡単なフェーズは早期終了します。",
    },
    "zh-CN": {
        "Choose the doctrine response for each intent; two correct strikes can end this easy phase early.": "根据战术应对每个意图；两次正确命中即可提前结束这一简单阶段。",
    },
    "hi": {
        "Choose the doctrine response for each intent; two correct strikes can end this easy phase early.": "हर इरादे के लिए रणनीति के अनुसार प्रतिक्रिया चुनें; दो सही वार इस आसान चरण को जल्दी समाप्त कर सकते हैं।",
    },
    "ko": {
        "Choose the doctrine response for each intent; two correct strikes can end this easy phase early.": "각 의도에 맞는 전술 대응을 선택하세요. 정확한 타격 두 번이면 이 쉬운 페이즈를 조기에 끝낼 수 있습니다.",
    },
    "es": {
        "Choose the doctrine response for each intent; two correct strikes can end this easy phase early.": "Elige la respuesta doctrinal para cada intención; dos golpes correctos pueden terminar antes esta fase sencilla.",
    },
    "fr": {
        "Choose the doctrine response for each intent; two correct strikes can end this easy phase early.": "Choisissez la réponse doctrinale pour chaque intention ; deux frappes correctes peuvent terminer cette phase facile plus tôt.",
    },
    "de": {
        "Choose the doctrine response for each intent; two correct strikes can end this easy phase early.": "Wähle für jede Absicht die passende Doktrinreaktion; zwei richtige Treffer können diese einfache Phase vorzeitig beenden.",
    },
}


# Answer-first copy is intentionally short. Arcade supports all nine account
# locales; these strings are translated independently from optional proof copy.
_ANSWER_MODE_COPY = {
    "vi": {
        "Enter the answer only.": "Chỉ cần nhập đáp án.",
        "Find the single reversed claim. Enter only: E-XX occurred before E-YY. A valid path must fit the relay window; unrelated events have no fixed order.": "Tìm mệnh đề bị đảo chiều duy nhất. Chỉ nhập: E-XX xảy ra trước E-YY. Đường nhân quả phải nằm trong giới hạn độ trễ; sự kiện không liên quan không có thứ tự cố định.",
        "Answer with the overloaded link only (for example: LINK C). Use the controls to isolate it, connect safe links and align the node.": "Chỉ nhập liên kết quá tải (ví dụ: LINK C). Dùng nút điều khiển để cô lập liên kết đó, nối các liên kết an toàn và căn chỉnh nút.",
        "Reverse Vigenere first, then Caesar; enter the exact decoded phrase only.": "Đảo ngược Vigenère trước, sau đó Caesar; chỉ nhập chính xác cụm từ đã giải mã.",
        "UNVERIFIED REPORTS (not admissible evidence):": "BÁO CÁO CHƯA XÁC MINH (không phải bằng chứng hợp lệ):",
        "Ignore these reports; only verified records define causality.": "Bỏ qua các báo cáo này; chỉ bản ghi đã xác minh mới xác định quan hệ nhân quả.",
        "Rail-fence layer: 3-rail zigzag, applied last; reverse it first.": "Lớp hoán vị Rail-fence: zíc-zắc 3 hàng, được áp dụng cuối; hãy đảo ngược trước.",
        "Reverse rail-fence first, then Vigenere, then Caesar; enter the exact decoded phrase only.": "Đảo ngược Rail-fence trước, tiếp theo là Vigenère rồi Caesar; chỉ nhập chính xác cụm từ đã giải mã.",
        "ENERGY RULE: a successful INTERRUPT restores 1 skill energy (up to the starting cap).": "QUY TẮC NĂNG LƯỢNG: INTERRUPT thành công hồi 1 năng lượng kỹ năng (tối đa mức ban đầu).",
    },
    "ja": {
        "Enter the answer only.": "答えのみを入力してください。",
        "Find the single reversed claim. Enter only: E-XX occurred before E-YY. A valid path must fit the relay window; unrelated events have no fixed order.": "逆転した主張を1つ特定してください。回答のみ入力：E-XX occurred before E-YY。因果経路は遅延上限内である必要があり、無関係なイベントに固定順序はありません。",
        "Answer with the overloaded link only (for example: LINK C). Use the controls to isolate it, connect safe links and align the node.": "過負荷リンクのみ入力してください（例：LINK C）。操作ボタンで隔離し、安全なリンクを接続してノードを調整してください。",
        "Reverse Vigenere first, then Caesar; enter the exact decoded phrase only.": "最初にヴィジュネルを逆変換し、次にシーザーを戻してください。復号した語句のみを正確に入力してください。",
        "UNVERIFIED REPORTS (not admissible evidence):": "未検証レポート（証拠として使用不可）：",
        "Ignore these reports; only verified records define causality.": "これらの報告は無視してください。因果関係を定めるのは検証済み記録のみです。",
        "Rail-fence layer: 3-rail zigzag, applied last; reverse it first.": "レールフェンス層：3段ジグザグを最後に適用。最初に逆変換してください。",
        "Reverse rail-fence first, then Vigenere, then Caesar; enter the exact decoded phrase only.": "最初にレールフェンスを逆変換し、次にヴィジュネル、最後にシーザーを戻してください。復号語句のみを正確に入力してください。",
        "ENERGY RULE: a successful INTERRUPT restores 1 skill energy (up to the starting cap).": "エネルギールール：INTERRUPTに成功するとスキルエネルギーが1回復します（初期上限まで）。",
    },
    "zh-CN": {
        "Enter the answer only.": "只需填写答案。",
        "Find the single reversed claim. Enter only: E-XX occurred before E-YY. A valid path must fit the relay window; unrelated events have no fixed order.": "找出唯一被颠倒的命题。只填写答案：E-XX occurred before E-YY。因果路径必须符合延迟窗口；无关事件没有固定顺序。",
        "Answer with the overloaded link only (for example: LINK C). Use the controls to isolate it, connect safe links and align the node.": "只填写过载链路（例如 LINK C）。使用控制按钮隔离该链路、连接安全链路并校准节点。",
        "Reverse Vigenere first, then Caesar; enter the exact decoded phrase only.": "先逆向维吉尼亚，再撤销凯撒位移；只需准确填写解出的短语。",
        "UNVERIFIED REPORTS (not admissible evidence):": "未验证报告（不可作为证据）：",
        "Ignore these reports; only verified records define causality.": "忽略这些报告；只有已验证记录才能确定因果关系。",
        "Rail-fence layer: 3-rail zigzag, applied last; reverse it first.": "栅栏式换位层：最后应用三轨之字形排列；请先逆转此层。",
        "Reverse rail-fence first, then Vigenere, then Caesar; enter the exact decoded phrase only.": "先逆转栅栏式换位，再逆转维吉尼亚，最后撤销凯撒位移；只填写准确解出的短语。",
        "ENERGY RULE: a successful INTERRUPT restores 1 skill energy (up to the starting cap).": "能量规则：成功使用 INTERRUPT 会恢复 1 点技能能量（不超过初始上限）。",
    },
    "hi": {
        "Enter the answer only.": "केवल उत्तर दर्ज करें।",
        "Find the single reversed claim. Enter only: E-XX occurred before E-YY. A valid path must fit the relay window; unrelated events have no fixed order.": "एकमात्र उलटे दावे को पहचानें। केवल उत्तर दें: E-XX occurred before E-YY। कारण-पथ रिले समय-सीमा में होना चाहिए; असंबंधित घटनाओं का निश्चित क्रम नहीं है।",
        "Answer with the overloaded link only (for example: LINK C). Use the controls to isolate it, connect safe links and align the node.": "केवल ओवरलोड लिंक लिखें (उदाहरण: LINK C)। नियंत्रणों से उसे अलग करें, सुरक्षित लिंक जोड़ें और नोड संरेखित करें।",
        "Reverse Vigenere first, then Caesar; enter the exact decoded phrase only.": "पहले Vigenere को उलटें, फिर Caesar शिफ्ट हटाएँ; केवल सटीक डिकोड किया गया वाक्यांश दर्ज करें।",
        "UNVERIFIED REPORTS (not admissible evidence):": "असत्यापित रिपोर्ट (प्रमाण के रूप में मान्य नहीं):",
        "Ignore these reports; only verified records define causality.": "इन रिपोर्टों को अनदेखा करें; केवल सत्यापित रिकॉर्ड ही कारण संबंध तय करते हैं।",
        "Rail-fence layer: 3-rail zigzag, applied last; reverse it first.": "रेल-फेंस परत: अंत में लागू 3-पंक्ति ज़िगज़ैग; इसे सबसे पहले उलटें।",
        "Reverse rail-fence first, then Vigenere, then Caesar; enter the exact decoded phrase only.": "पहले रेल-फेंस को उलटें, फिर Vigenere और अंत में Caesar को उलटें; केवल सटीक डिकोड किया गया वाक्यांश दर्ज करें।",
        "ENERGY RULE: a successful INTERRUPT restores 1 skill energy (up to the starting cap).": "ऊर्जा नियम: सफल INTERRUPT से 1 कौशल ऊर्जा वापस मिलती है (प्रारंभिक सीमा तक)।",
    },
    "ko": {
        "Enter the answer only.": "정답만 입력하세요.",
        "Find the single reversed claim. Enter only: E-XX occurred before E-YY. A valid path must fit the relay window; unrelated events have no fixed order.": "방향이 뒤집힌 주장 하나를 찾으세요. 답만 입력하세요: E-XX occurred before E-YY. 인과 경로는 지연 한도 안에 있어야 하며 무관한 사건에는 고정된 순서가 없습니다.",
        "Answer with the overloaded link only (for example: LINK C). Use the controls to isolate it, connect safe links and align the node.": "과부하 링크만 입력하세요(예: LINK C). 컨트롤로 해당 링크를 격리하고 안전한 링크를 연결한 뒤 노드를 정렬하세요.",
        "Reverse Vigenere first, then Caesar; enter the exact decoded phrase only.": "먼저 비제네르를 역변환한 다음 카이사르를 되돌리세요. 복호화된 문구만 정확히 입력하세요.",
        "UNVERIFIED REPORTS (not admissible evidence):": "미검증 보고서(증거로 사용할 수 없음):",
        "Ignore these reports; only verified records define causality.": "이 보고서는 무시하세요. 인과관계는 검증된 기록만으로 판단합니다.",
        "Rail-fence layer: 3-rail zigzag, applied last; reverse it first.": "레일 펜스 계층: 마지막에 적용된 3단 지그재그입니다. 가장 먼저 역변환하세요.",
        "Reverse rail-fence first, then Vigenere, then Caesar; enter the exact decoded phrase only.": "먼저 레일 펜스를 역변환하고 비제네르, 카이사르 순서로 되돌리세요. 해독 문구만 정확히 입력하세요.",
        "ENERGY RULE: a successful INTERRUPT restores 1 skill energy (up to the starting cap).": "에너지 규칙: INTERRUPT 성공 시 스킬 에너지가 1 회복됩니다(초기 상한까지).",
    },
    "es": {
        "Enter the answer only.": "Introduce solo la respuesta.",
        "Find the single reversed claim. Enter only: E-XX occurred before E-YY. A valid path must fit the relay window; unrelated events have no fixed order.": "Encuentra la única afirmación invertida. Escribe solo la respuesta: E-XX ocurrió antes que E-YY. La ruta causal debe respetar el límite de demora; los eventos no relacionados no tienen un orden fijo.",
        "Answer with the overloaded link only (for example: LINK C). Use the controls to isolate it, connect safe links and align the node.": "Indica solo el enlace sobrecargado (por ejemplo, LINK C). Usa los controles para aislarlo, conectar los enlaces seguros y alinear el nodo.",
        "Reverse Vigenere first, then Caesar; enter the exact decoded phrase only.": "Invierte primero Vigenère y después César; introduce únicamente la frase descifrada exacta.",
        "UNVERIFIED REPORTS (not admissible evidence):": "INFORMES NO VERIFICADOS (no son pruebas válidas):",
        "Ignore these reports; only verified records define causality.": "Ignora estos informes; solo los registros verificados determinan la causalidad.",
        "Rail-fence layer: 3-rail zigzag, applied last; reverse it first.": "Capa Rail-fence: zigzag de 3 raíles aplicado al final; inviértelo primero.",
        "Reverse rail-fence first, then Vigenere, then Caesar; enter the exact decoded phrase only.": "Invierte primero Rail-fence, después Vigenère y por último César; introduce solo la frase descifrada exacta.",
        "ENERGY RULE: a successful INTERRUPT restores 1 skill energy (up to the starting cap).": "REGLA DE ENERGÍA: un INTERRUPT exitoso restaura 1 punto de energía de habilidad (hasta el límite inicial).",
    },
    "fr": {
        "Enter the answer only.": "Saisissez uniquement la réponse.",
        "Find the single reversed claim. Enter only: E-XX occurred before E-YY. A valid path must fit the relay window; unrelated events have no fixed order.": "Repérez l’unique affirmation inversée. Saisissez uniquement la réponse : E-XX s’est produit avant E-YY. Le chemin causal doit respecter la fenêtre de délai ; les événements sans lien n’ont pas d’ordre fixe.",
        "Answer with the overloaded link only (for example: LINK C). Use the controls to isolate it, connect safe links and align the node.": "Indiquez uniquement la liaison en surcharge (ex. : LINK C). Utilisez les commandes pour l’isoler, connecter les liaisons sûres et aligner le nœud.",
        "Reverse Vigenere first, then Caesar; enter the exact decoded phrase only.": "Inversez d’abord Vigenère, puis César ; saisissez uniquement la phrase déchiffrée exacte.",
        "UNVERIFIED REPORTS (not admissible evidence):": "RAPPORTS NON VÉRIFIÉS (preuves non recevables) :",
        "Ignore these reports; only verified records define causality.": "Ignorez ces rapports ; seuls les relevés vérifiés établissent la causalité.",
        "Rail-fence layer: 3-rail zigzag, applied last; reverse it first.": "Couche Rail-fence : zigzag à 3 rails appliqué en dernier ; inversez-la en premier.",
        "Reverse rail-fence first, then Vigenere, then Caesar; enter the exact decoded phrase only.": "Inversez d’abord Rail-fence, puis Vigenère et enfin César ; saisissez uniquement la phrase exacte déchiffrée.",
        "ENERGY RULE: a successful INTERRUPT restores 1 skill energy (up to the starting cap).": "RÈGLE D’ÉNERGIE : un INTERRUPT réussi restaure 1 point d’énergie de compétence (jusqu’au plafond initial).",
    },
    "de": {
        "Enter the answer only.": "Gib nur die Antwort ein.",
        "Find the single reversed claim. Enter only: E-XX occurred before E-YY. A valid path must fit the relay window; unrelated events have no fixed order.": "Finde die einzige umgekehrte Behauptung. Gib nur die Antwort ein: E-XX trat vor E-YY auf. Der Kausalpfad muss innerhalb des Verzögerungsfensters liegen; unabhängige Ereignisse haben keine feste Reihenfolge.",
        "Answer with the overloaded link only (for example: LINK C). Use the controls to isolate it, connect safe links and align the node.": "Gib nur die überlastete Verbindung an (z. B. LINK C). Nutze die Steuerelemente, um sie zu isolieren, sichere Verbindungen herzustellen und den Knoten auszurichten.",
        "Reverse Vigenere first, then Caesar; enter the exact decoded phrase only.": "Kehre zuerst Vigenère und danach Caesar um; gib nur die exakt entschlüsselte Phrase ein.",
        "UNVERIFIED REPORTS (not admissible evidence):": "UNBESTÄTIGTE MELDUNGEN (keine zulässigen Beweise):",
        "Ignore these reports; only verified records define causality.": "Ignoriere diese Meldungen; nur bestätigte Aufzeichnungen belegen Kausalität.",
        "Rail-fence layer: 3-rail zigzag, applied last; reverse it first.": "Rail-Fence-Schicht: zuletzt angewandtes 3-Bahn-Zickzack; zuerst rückgängig machen.",
        "Reverse rail-fence first, then Vigenere, then Caesar; enter the exact decoded phrase only.": "Kehre zuerst Rail-Fence, danach Vigenère und zuletzt Caesar um; gib nur die exakt entschlüsselte Phrase ein.",
        "ENERGY RULE: a successful INTERRUPT restores 1 skill energy (up to the starting cap).": "ENERGIE-REGEL: Ein erfolgreicher INTERRUPT stellt 1 Fertigkeitsenergie wieder her (bis zum Startlimit).",
    },
}


_ADDITIONAL_LOCALE_PROMPT_COPY = {
    "es": {
        "ASTRAL PARADOX / CAUSAL GRAPH INVESTIGATION": "ASTRAL PARADOX / INVESTIGACIÓN DEL GRAFO CAUSAL",
        "DISPUTED CLAIMS:": "AFIRMACIONES EN DISPUTA:",
        " occurred before ": " ocurrió antes que ",
        "FRACTURE / DUAL-LIMIT ROUTING": "FRACTURE / RUTAS CON DOBLE LÍMITE",
        "ACTIVE LINK TELEMETRY": "TELEMETRÍA DE ENLACES ACTIVOS",
        "Effective = LOAD + phase bonus only when phases match.": "Carga efectiva = CARGA + bonificación de fase solo si las fases coinciden.",
        "Effective load = LOAD.": "Carga efectiva = CARGA.",
        "Safe iff effective load ≤ reactor limit AND local bus cap; equality is safe.": "Seguro si la carga efectiva ≤ límite del reactor Y capacidad local; la igualdad es segura.",
        "Isolate the sole overload, connect every safe link, and align the node.": "Aísla el único enlace sobrecargado, conecta los enlaces seguros y alinea el nodo.",
        "CIPHER WORKBENCH / LAYERED SIGNAL": "MESA DE CIFRADO / SEÑAL MULTICAPA",
        "Ciphertext:": "Texto cifrado:",
        "Key clue:": "Pista de la clave:",
        "Second layer:": "Segunda capa:",
        "ASTRAL RAID / TACTICAL INCIDENT": "ASTRAL RAID / INCIDENTE TÁCTICO",
        "Environmental anomaly:": "Anomalía ambiental:",
        "Telegraphed sequence:": "Secuencia anunciada:",
        "Doctrine:": "Doctrina:",
        "Match each intent to the adjusted response; plan all three turns and conserve energy.": "Asocia cada intención con la respuesta ajustada; planifica los tres turnos y conserva energía.",
        "Key length:": "Longitud de la clave:",
        "letters.": "letras.",
        "Key alignment: begin at position": "Alineación de clave: comienza en la posición",
        ", then wrap through the key.": " y continúa desde el principio al llegar al final.",
        "Caesar shift by": "Desplazamiento César:",
        "Incident ": "Incidente ",
        " · Hostile:": " · Enemigo:",
        " Arena:": " Escenario:",
        "Party integrity:": "Integridad del equipo:",
        "Warden integrity:": "Integridad del Guardián:",
        "Skill energy:": "Energía de habilidad:",
    },
    "fr": {
        "ASTRAL PARADOX / CAUSAL GRAPH INVESTIGATION": "ASTRAL PARADOX / ENQUÊTE SUR LE GRAPHE CAUSAL",
        "DISPUTED CLAIMS:": "AFFIRMATIONS À VÉRIFIER :",
        " occurred before ": " s’est produit avant ",
        "FRACTURE / DUAL-LIMIT ROUTING": "FRACTURE / ROUTAGE À DOUBLE LIMITE",
        "ACTIVE LINK TELEMETRY": "TÉLÉMÉTRIE DES LIAISONS ACTIVES",
        "Effective = LOAD + phase bonus only when phases match.": "Charge effective = CHARGE + bonus de phase uniquement si les phases correspondent.",
        "Effective load = LOAD.": "Charge effective = CHARGE.",
        "Safe iff effective load ≤ reactor limit AND local bus cap; equality is safe.": "Sûr si la charge effective ≤ limite du réacteur ET capacité locale ; l’égalité est sûre.",
        "Isolate the sole overload, connect every safe link, and align the node.": "Isolez la seule liaison en surcharge, connectez les liaisons sûres et alignez le nœud.",
        "CIPHER WORKBENCH / LAYERED SIGNAL": "ATELIER DE CHIFFREMENT / SIGNAL MULTICOUCHE",
        "Ciphertext:": "Texte chiffré :",
        "Key clue:": "Indice de clé :",
        "Second layer:": "Deuxième couche :",
        "ASTRAL RAID / TACTICAL INCIDENT": "ASTRAL RAID / INCIDENT TACTIQUE",
        "Environmental anomaly:": "Anomalie environnementale :",
        "Telegraphed sequence:": "Séquence annoncée :",
        "Doctrine:": "Doctrine :",
        "Match each intent to the adjusted response; plan all three turns and conserve energy.": "Associez chaque intention à la réponse ajustée ; planifiez les trois tours et économisez l’énergie.",
        "Key length:": "Longueur de clé :",
        "letters.": "lettres.",
        "Key alignment: begin at position": "Alignement de clé : commencer à la position",
        ", then wrap through the key.": " puis reprendre au début après la fin de la clé.",
        "Caesar shift by": "Décalage de César :",
        "Incident ": "Incident ",
        " · Hostile:": " · Ennemi :",
        " Arena:": " Arène :",
        "Party integrity:": "Intégrité de l’équipe :",
        "Warden integrity:": "Intégrité du Gardien :",
        "Skill energy:": "Énergie de compétence :",
    },
    "de": {
        "ASTRAL PARADOX / CAUSAL GRAPH INVESTIGATION": "ASTRAL PARADOX / UNTERSUCHUNG DES KAUSALGRAPHEN",
        "DISPUTED CLAIMS:": "STRITTIGE AUSSAGEN:",
        " occurred before ": " trat vor ",
        "FRACTURE / DUAL-LIMIT ROUTING": "FRACTURE / ROUTING MIT DOPPELTEM GRENZWERT",
        "ACTIVE LINK TELEMETRY": "TELEMETRIE AKTIVER VERBINDUNGEN",
        "Effective = LOAD + phase bonus only when phases match.": "Effektive Last = LAST + Phasenbonus nur bei übereinstimmender Phase.",
        "Effective load = LOAD.": "Effektive Last = LAST.",
        "Safe iff effective load ≤ reactor limit AND local bus cap; equality is safe.": "Sicher, wenn effektive Last ≤ Reaktorgrenze UND lokale Busgrenze; Gleichheit ist sicher.",
        "Isolate the sole overload, connect every safe link, and align the node.": "Isoliere die einzige überlastete Verbindung, verbinde alle sicheren Verbindungen und richte den Knoten aus.",
        "CIPHER WORKBENCH / LAYERED SIGNAL": "CIPHER-WERKBANK / MEHRSCHICHTIGES SIGNAL",
        "Ciphertext:": "Chiffretext:",
        "Key clue:": "Schlüsselhinweis:",
        "Second layer:": "Zweite Ebene:",
        "ASTRAL RAID / TACTICAL INCIDENT": "ASTRAL RAID / TAKTISCHER ZWISCHENFALL",
        "Environmental anomaly:": "Umweltanomalie:",
        "Telegraphed sequence:": "Angekündigte Sequenz:",
        "Doctrine:": "Doktrin:",
        "Match each intent to the adjusted response; plan all three turns and conserve energy.": "Ordne jeder Absicht die angepasste Reaktion zu, plane alle drei Runden und spare Energie.",
        "Key length:": "Schlüssellänge:",
        "letters.": "Buchstaben.",
        "Key alignment: begin at position": "Schlüsselstart: beginne an Position",
        ", then wrap through the key.": " und setze den Schlüssel zyklisch fort.",
        "Caesar shift by": "Caesar-Verschiebung:",
        "Incident ": "Vorfall ",
        " · Hostile:": " · Gegner:",
        " Arena:": " Arena:",
        "Party integrity:": "Teamzustand:",
        "Warden integrity:": "Wächterzustand:",
        "Skill energy:": "Fertigkeitsenergie:",
        " · PHASE ": " · PHASE ",
    },
}

_ARCHETYPE_PROMPT_COPY = {
    "vi": {
        "ASTRAL PARADOX / CAUSAL INTERVENTION": "ASTRAL PARADOX / CAN THIỆP NHÂN QUẢ",
        "INTERVENTION: the verified edge ": "CAN THIỆP: cạnh đã xác minh ",
        " fails and is removed.": " bị lỗi và bị loại bỏ.",
        "Which events can no longer be reached from ": "Những sự kiện nào không còn có thể đi tới từ ",
        " through verified records?": " bằng các bản ghi đã xác minh?",
        "Enter every affected event ID in ascending order, separated by spaces.": "Nhập tất cả mã sự kiện bị ảnh hưởng theo thứ tự tăng dần, cách nhau bằng dấu cách.",
        "FRACTURE / MINIMUM-CUT ISOLATION": "FRACTURE / CÔ LẬP MINIMUM CUT",
        "Directed links · Source S · Critical node T": "Liên kết có hướng · Nguồn S · Nút trọng yếu T",
        " · ISOLATION COST ": " · CHI PHÍ CÔ LẬP ",
        "Disconnect S from T with the minimum total isolation cost.": "Ngắt kết nối S khỏi T với tổng chi phí cô lập thấp nhất.",
        "Report the selected link IDs in ascending order and the total cost.": "Nhập mã các liên kết được chọn theo thứ tự tăng dần, sau đó là tổng chi phí.",
        "KNOWN-PLAINTEXT CRIB: ": "MẪU BẢN RÕ ĐÃ BIẾT: ",
        " (before transposition).": " (trước lớp hoán vị).",
        "INTEGRITY CHECK: weighted character checksum mod 997 = ": "KIỂM TRA TOÀN VẸN: checksum ký tự có trọng số modulo 997 = ",
        "Recover the phrase, then verify its checksum before submission.": "Giải mã cụm từ, sau đó xác minh checksum trước khi nộp.",
        "TURN-ORDER LINK: a successful INTERRUPT plants 12 delayed damage.": "LIÊN KẾT THỨ TỰ LƯỢT: INTERRUPT thành công đặt trước 12 sát thương trì hoãn.",
        "That damage resolves at the start of the next turn before its action.": "Sát thương đó được áp dụng đầu lượt kế tiếp, trước hành động của lượt.",
        "Plan the sequence; a delayed strike can finish the Warden before another action.": "Hãy lập kế hoạch chuỗi hành động; đòn đánh trì hoãn có thể hạ Warden trước hành động tiếp theo.",
        "Trace every route from the source; do not assume a node depends on only one incoming edge.": "Theo dõi mọi tuyến từ nút nguồn; đừng mặc định một nút chỉ phụ thuộc vào một cạnh đi vào.",
        "Temporarily remove the failed edge, then recompute reachability. Alternate routes keep an event supported.": "Tạm thời loại bỏ cạnh bị lỗi rồi tính lại khả năng tiếp cận. Tuyến thay thế có thể vẫn giữ được bằng chứng cho một sự kiện.",
        "Compare reachability before and after removing ": "So sánh khả năng tiếp cận trước và sau khi loại bỏ ",
        "Use the known-plaintext crib to verify the repeating-key alignment.": "Dùng mẫu bản rõ đã biết để kiểm tra vị trí căn chỉnh của khóa lặp.",
        "After reversing every layer, recompute the weighted checksum modulo 997.": "Sau khi đảo ngược mọi lớp mã hóa, tính lại checksum có trọng số modulo 997.",
        "The expected integrity checksum is ": "Checksum toàn vẹn dự kiến là ",
        "A cut must block every directed route from S to T, not just one visible path.": "Một lát cắt phải chặn mọi tuyến có hướng từ S đến T, không chỉ một đường đi đang nhìn thấy.",
        "Compare the total isolation cost of candidate edge sets and verify that no S-to-T route survives.": "So sánh tổng chi phí cô lập của các tập cạnh ứng viên và xác nhận không còn tuyến S–T nào.",
        "Check the two branches and the cross-links before choosing a cut.": "Kiểm tra hai nhánh và các liên kết chéo trước khi chọn lát cắt.",
        "Consider whether a successful Interrupt now will resolve as damage before the next action.": "Hãy cân nhắc liệu Interrupt thành công ở lượt này có gây sát thương trước hành động kế tiếp hay không.",
        "The delayed strike resolves before the next turn's response, so order matters.": "Đòn đánh trì hoãn được áp dụng trước phản ứng ở lượt kế tiếp, vì vậy thứ tự rất quan trọng.",
        "Preserve a valid response for the following intent after scheduling the delayed strike.": "Sau khi đặt trước đòn đánh trì hoãn, hãy giữ lại phản ứng phù hợp cho ý đồ kế tiếp.",
        "Formula: sum(1-based position × Unicode code point); include spaces and punctuation.": "Công thức: tổng (vị trí bắt đầu từ 1 × mã Unicode); tính cả dấu cách và dấu câu."
    },
    "ja": {
        "ASTRAL PARADOX / CAUSAL INTERVENTION": "ASTRAL PARADOX / 因果介入",
        "INTERVENTION: the verified edge ": "介入：検証済みエッジ ",
        " fails and is removed.": " が失敗し、削除されます。",
        "Which events can no longer be reached from ": "検証済み記録を使っても、次のイベントから到達できなくなるのはどれですか：",
        " through verified records?": "",
        "Enter every affected event ID in ascending order, separated by spaces.": "影響を受けるイベントIDを昇順で、スペース区切りで入力してください。",
        "FRACTURE / MINIMUM-CUT ISOLATION": "FRACTURE / 最小カット隔離",
        "Directed links · Source S · Critical node T": "有向リンク · 始点 S · 重要ノード T",
        " · ISOLATION COST ": " · 隔離コスト ",
        "Disconnect S from T with the minimum total isolation cost.": "合計隔離コストが最小になるようにSからTへの接続を遮断してください。",
        "Report the selected link IDs in ascending order and the total cost.": "選択したリンクIDを昇順で入力し、最後に合計コストを記入してください。",
        "KNOWN-PLAINTEXT CRIB: ": "既知平文の手掛かり：",
        " (before transposition).": "（転置前）。",
        "INTEGRITY CHECK: weighted character checksum mod 997 = ": "整合性チェック：文字の重み付きチェックサム mod 997 = ",
        "Recover the phrase, then verify its checksum before submission.": "フレーズを復号し、提出前にチェックサムを確認してください。",
        "TURN-ORDER LINK: a successful INTERRUPT plants 12 delayed damage.": "ターン順序ルール：INTERRUPTに成功すると12の遅延ダメージを設定します。",
        "That damage resolves at the start of the next turn before its action.": "そのダメージは次のターンの行動前に適用されます。",
        "Plan the sequence; a delayed strike can finish the Warden before another action.": "順序を計画してください。遅延攻撃で次の行動前にWardenを倒せる場合があります。",
        "Trace every route from the source; do not assume a node depends on only one incoming edge.": "始点からすべての経路をたどり、各ノードが1本の入力エッジだけに依存すると決めつけないでください。",
        "Temporarily remove the failed edge, then recompute reachability. Alternate routes keep an event supported.": "故障したエッジを一時的に除外し、到達可能性を再計算します。代替経路があればイベントは引き続き裏付けられます。",
        "Compare reachability before and after removing ": "削除前後の到達可能性を比較してください：",
        "Use the known-plaintext crib to verify the repeating-key alignment.": "既知平文の手掛かりを使って、反復鍵の位置合わせを確認してください。",
        "After reversing every layer, recompute the weighted checksum modulo 997.": "すべての層を逆変換した後、重み付きチェックサム mod 997 を再計算してください。",
        "The expected integrity checksum is ": "期待される整合性チェックサム：",
        "A cut must block every directed route from S to T, not just one visible path.": "カットは、目に見える1本の経路だけでなく、SからTへのすべての有向経路を遮断する必要があります。",
        "Compare the total isolation cost of candidate edge sets and verify that no S-to-T route survives.": "候補となるエッジ集合の隔離コスト合計を比較し、SからTへの経路が残らないことを確認してください。",
        "Check the two branches and the cross-links before choosing a cut.": "カットを選ぶ前に、2つの分岐と交差リンクを確認してください。",
        "Consider whether a successful Interrupt now will resolve as damage before the next action.": "今Interruptに成功すると、次の行動前にダメージが発生するか考えてください。",
        "The delayed strike resolves before the next turn's response, so order matters.": "遅延攻撃は次のターンの行動前に適用されるため、順序が重要です。",
        "Preserve a valid response for the following intent after scheduling the delayed strike.": "遅延攻撃を設定した後も、次の意図に対する有効な対応を残してください。",
        "Formula: sum(1-based position × Unicode code point); include spaces and punctuation.": "式：1から始まる位置 × Unicodeコードポイントの合計。スペースと句読点も含めます。"
    },
    "zh-CN": {
        "ASTRAL PARADOX / CAUSAL INTERVENTION": "ASTRAL PARADOX / 因果干预",
        "INTERVENTION: the verified edge ": "干预：已验证的边 ",
        " fails and is removed.": " 失效并被移除。",
        "Which events can no longer be reached from ": "从以下事件出发，哪些事件将不再能通过已验证记录到达：",
        " through verified records?": "",
        "Enter every affected event ID in ascending order, separated by spaces.": "按升序输入所有受影响的事件 ID，并用空格分隔。",
        "FRACTURE / MINIMUM-CUT ISOLATION": "FRACTURE / 最小割隔离",
        "Directed links · Source S · Critical node T": "有向链路 · 源点 S · 关键节点 T",
        " · ISOLATION COST ": " · 隔离成本 ",
        "Disconnect S from T with the minimum total isolation cost.": "以最低总隔离成本切断 S 到 T 的所有路径。",
        "Report the selected link IDs in ascending order and the total cost.": "按升序填写所选链路 ID，并填写总成本。",
        "KNOWN-PLAINTEXT CRIB: ": "已知明文线索：",
        " (before transposition).": "（换位前）。",
        "INTEGRITY CHECK: weighted character checksum mod 997 = ": "完整性校验：字符加权校验和 mod 997 = ",
        "Recover the phrase, then verify its checksum before submission.": "解出短语后，请在提交前验证校验和。",
        "TURN-ORDER LINK: a successful INTERRUPT plants 12 delayed damage.": "回合顺序规则：成功使用 INTERRUPT 会预置 12 点延迟伤害。",
        "That damage resolves at the start of the next turn before its action.": "该伤害会在下一回合行动开始前结算。",
        "Plan the sequence; a delayed strike can finish the Warden before another action.": "规划行动顺序；延迟攻击可能在下一次行动前击败 Warden。",
        "Trace every route from the source; do not assume a node depends on only one incoming edge.": "从源点追踪所有路径；不要假设一个节点只依赖一条入边。",
        "Temporarily remove the failed edge, then recompute reachability. Alternate routes keep an event supported.": "暂时移除故障边，再重新计算可达性。替代路径可能仍能支持某个事件。",
        "Compare reachability before and after removing ": "比较移除前后的可达性：",
        "Use the known-plaintext crib to verify the repeating-key alignment.": "使用已知明文线索核对重复密钥的对齐位置。",
        "After reversing every layer, recompute the weighted checksum modulo 997.": "逆转所有加密层后，重新计算模 997 的加权校验和。",
        "The expected integrity checksum is ": "预期完整性校验和为 ",
        "A cut must block every directed route from S to T, not just one visible path.": "割集必须阻断从 S 到 T 的所有有向路径，而不只是其中一条可见路径。",
        "Compare the total isolation cost of candidate edge sets and verify that no S-to-T route survives.": "比较候选边集的总隔离成本，并确认没有任何 S 到 T 的路径残留。",
        "Check the two branches and the cross-links before choosing a cut.": "选择割集前，检查两条分支和交叉链路。",
        "Consider whether a successful Interrupt now will resolve as damage before the next action.": "考虑现在成功使用 Interrupt 是否会在下一次行动前结算伤害。",
        "The delayed strike resolves before the next turn's response, so order matters.": "延迟攻击会在下一回合响应前结算，因此顺序很重要。",
        "Preserve a valid response for the following intent after scheduling the delayed strike.": "安排延迟攻击后，仍要为下一个意图保留有效应对方式。",
        "Formula: sum(1-based position × Unicode code point); include spaces and punctuation.": "公式：从 1 开始的位置 × Unicode 码点之和；空格和标点也要计入。"
    },
    "hi": {
        "ASTRAL PARADOX / CAUSAL INTERVENTION": "ASTRAL PARADOX / कारणात्मक हस्तक्षेप",
        "INTERVENTION: the verified edge ": "हस्तक्षेप: सत्यापित किनारा ",
        " fails and is removed.": " विफल होकर हटा दिया जाता है।",
        "Which events can no longer be reached from ": "सत्यापित रिकॉर्ड के माध्यम से अब किन घटनाओं तक पहुँचना संभव नहीं होगा, स्रोत ",
        " through verified records?": " से?",
        "Enter every affected event ID in ascending order, separated by spaces.": "सभी प्रभावित इवेंट ID बढ़ते क्रम में, स्पेस से अलग करके दर्ज करें।",
        "FRACTURE / MINIMUM-CUT ISOLATION": "FRACTURE / न्यूनतम-कट अलगाव",
        "Directed links · Source S · Critical node T": "दिशात्मक लिंक · स्रोत S · महत्वपूर्ण नोड T",
        " · ISOLATION COST ": " · अलगाव लागत ",
        "Disconnect S from T with the minimum total isolation cost.": "न्यूनतम कुल अलगाव लागत के साथ S को T से अलग करें।",
        "Report the selected link IDs in ascending order and the total cost.": "चुने गए लिंक ID बढ़ते क्रम में और कुल लागत दर्ज करें।",
        "KNOWN-PLAINTEXT CRIB: ": "ज्ञात-प्लेनटेक्स्ट संकेत: ",
        " (before transposition).": " (ट्रांसपोज़िशन से पहले)।",
        "INTEGRITY CHECK: weighted character checksum mod 997 = ": "अखंडता जाँच: भारित अक्षर checksum mod 997 = ",
        "Recover the phrase, then verify its checksum before submission.": "वाक्यांश डिकोड करें और जमा करने से पहले checksum सत्यापित करें।",
        "TURN-ORDER LINK: a successful INTERRUPT plants 12 delayed damage.": "टर्न-ऑर्डर नियम: सफल INTERRUPT 12 विलंबित नुकसान तय करता है।",
        "That damage resolves at the start of the next turn before its action.": "यह नुकसान अगले टर्न की कार्रवाई से पहले लागू होता है।",
        "Plan the sequence; a delayed strike can finish the Warden before another action.": "क्रम की योजना बनाएँ; विलंबित हमला अगली कार्रवाई से पहले Warden को हरा सकता है।",
        "Trace every route from the source; do not assume a node depends on only one incoming edge.": "स्रोत से हर मार्ग का पता लगाएँ; यह न मानें कि कोई नोड केवल एक आने वाले लिंक पर निर्भर है।",
        "Temporarily remove the failed edge, then recompute reachability. Alternate routes keep an event supported.": "खराब लिंक को अस्थायी रूप से हटाएँ और पहुँच की फिर से गणना करें। वैकल्पिक मार्ग किसी घटना को समर्थित रख सकते हैं।",
        "Compare reachability before and after removing ": "हटाने से पहले और बाद की पहुँच की तुलना करें: ",
        "Use the known-plaintext crib to verify the repeating-key alignment.": "दोहराई जाने वाली कुंजी का संरेखण जाँचने के लिए ज्ञात-प्लेनटेक्स्ट संकेत का उपयोग करें।",
        "After reversing every layer, recompute the weighted checksum modulo 997.": "हर परत को उलटने के बाद भारित checksum modulo 997 फिर से निकालें।",
        "The expected integrity checksum is ": "अपेक्षित अखंडता checksum है ",
        "A cut must block every directed route from S to T, not just one visible path.": "कट को S से T तक हर दिशात्मक मार्ग रोकना चाहिए, केवल एक दिखाई देने वाला मार्ग नहीं।",
        "Compare the total isolation cost of candidate edge sets and verify that no S-to-T route survives.": "संभावित लिंक-समूहों की कुल अलगाव लागत की तुलना करें और सुनिश्चित करें कि S से T तक कोई मार्ग न बचे।",
        "Check the two branches and the cross-links before choosing a cut.": "कट चुनने से पहले दोनों शाखाओं और क्रॉस-लिंक की जाँच करें।",
        "Consider whether a successful Interrupt now will resolve as damage before the next action.": "सोचें कि अभी सफल Interrupt अगली कार्रवाई से पहले नुकसान लागू करेगा या नहीं।",
        "The delayed strike resolves before the next turn's response, so order matters.": "विलंबित प्रहार अगले टर्न की प्रतिक्रिया से पहले लागू होता है, इसलिए क्रम महत्वपूर्ण है।",
        "Preserve a valid response for the following intent after scheduling the delayed strike.": "विलंबित प्रहार तय करने के बाद अगले इरादे के लिए सही प्रतिक्रिया बचाकर रखें।",
        "Formula: sum(1-based position × Unicode code point); include spaces and punctuation.": "सूत्र: (1 से शुरू होने वाली स्थिति × Unicode कोड पॉइंट) का योग; स्पेस और विराम-चिह्न भी शामिल करें।"
    },
    "ko": {
        "ASTRAL PARADOX / CAUSAL INTERVENTION": "ASTRAL PARADOX / 인과 개입",
        "INTERVENTION: the verified edge ": "개입: 검증된 연결 ",
        " fails and is removed.": " 이 실패하여 제거됩니다.",
        "Which events can no longer be reached from ": "검증된 기록으로 다음 사건에서 더 이상 도달할 수 없는 사건은 무엇인가요: ",
        " through verified records?": "",
        "Enter every affected event ID in ascending order, separated by spaces.": "영향을 받는 모든 사건 ID를 오름차순으로 공백으로 구분해 입력하세요.",
        "FRACTURE / MINIMUM-CUT ISOLATION": "FRACTURE / 최소 컷 격리",
        "Directed links · Source S · Critical node T": "방향성 링크 · 시작점 S · 핵심 노드 T",
        " · ISOLATION COST ": " · 격리 비용 ",
        "Disconnect S from T with the minimum total isolation cost.": "최소 총 격리 비용으로 S와 T를 분리하세요.",
        "Report the selected link IDs in ascending order and the total cost.": "선택한 링크 ID를 오름차순으로 입력하고 총비용을 적으세요.",
        "KNOWN-PLAINTEXT CRIB: ": "알려진 평문 단서: ",
        " (before transposition).": " (전치 적용 전).",
        "INTEGRITY CHECK: weighted character checksum mod 997 = ": "무결성 검사: 가중 문자 체크섬 mod 997 = ",
        "Recover the phrase, then verify its checksum before submission.": "문구를 복호화한 뒤 제출 전에 체크섬을 확인하세요.",
        "TURN-ORDER LINK: a successful INTERRUPT plants 12 delayed damage.": "턴 순서 규칙: INTERRUPT 성공 시 지연 피해 12가 예약됩니다.",
        "That damage resolves at the start of the next turn before its action.": "해당 피해는 다음 턴의 행동 전에 적용됩니다.",
        "Plan the sequence; a delayed strike can finish the Warden before another action.": "순서를 계획하세요. 지연 공격이 다음 행동 전에 Warden을 처치할 수 있습니다.",
        "Trace every route from the source; do not assume a node depends on only one incoming edge.": "시작점에서 모든 경로를 추적하세요. 노드가 하나의 진입 링크에만 의존한다고 가정하지 마세요.",
        "Temporarily remove the failed edge, then recompute reachability. Alternate routes keep an event supported.": "고장 난 연결을 잠시 제거한 뒤 도달 가능성을 다시 계산하세요. 대체 경로가 사건을 계속 뒷받침할 수 있습니다.",
        "Compare reachability before and after removing ": "제거 전후의 도달 가능성을 비교하세요: ",
        "Use the known-plaintext crib to verify the repeating-key alignment.": "알려진 평문 단서로 반복 키의 정렬 위치를 확인하세요.",
        "After reversing every layer, recompute the weighted checksum modulo 997.": "모든 암호화 계층을 되돌린 뒤 가중 체크섬 mod 997을 다시 계산하세요.",
        "The expected integrity checksum is ": "예상 무결성 체크섬: ",
        "A cut must block every directed route from S to T, not just one visible path.": "컷은 보이는 경로 하나가 아니라 S에서 T로 향하는 모든 방향 경로를 차단해야 합니다.",
        "Compare the total isolation cost of candidate edge sets and verify that no S-to-T route survives.": "후보 링크 집합의 총 격리 비용을 비교하고 S-T 경로가 남지 않는지 확인하세요.",
        "Check the two branches and the cross-links before choosing a cut.": "컷을 선택하기 전에 두 분기와 교차 링크를 확인하세요.",
        "Consider whether a successful Interrupt now will resolve as damage before the next action.": "지금 Interrupt에 성공하면 다음 행동 전에 피해가 적용되는지 고려하세요.",
        "The delayed strike resolves before the next turn's response, so order matters.": "지연 공격은 다음 턴의 대응 전에 적용되므로 순서가 중요합니다.",
        "Preserve a valid response for the following intent after scheduling the delayed strike.": "지연 공격을 예약한 뒤에도 다음 의도에 대한 유효한 대응을 남겨 두세요.",
        "Formula: sum(1-based position × Unicode code point); include spaces and punctuation.": "공식: 1부터 시작하는 위치 × 유니코드 코드 포인트의 합입니다. 공백과 문장 부호도 포함하세요."
    },
    "es": {
        "ASTRAL PARADOX / CAUSAL INTERVENTION": "ASTRAL PARADOX / INTERVENCIÓN CAUSAL",
        "INTERVENTION: the verified edge ": "INTERVENCIÓN: la conexión verificada ",
        " fails and is removed.": " falla y se elimina.",
        "Which events can no longer be reached from ": "¿A qué eventos ya no se puede llegar desde ",
        " through verified records?": " mediante registros verificados?",
        "Enter every affected event ID in ascending order, separated by spaces.": "Introduce todos los ID afectados en orden ascendente, separados por espacios.",
        "FRACTURE / MINIMUM-CUT ISOLATION": "FRACTURE / AISLAMIENTO DE CORTE MÍNIMO",
        "Directed links · Source S · Critical node T": "Enlaces dirigidos · Origen S · Nodo crítico T",
        " · ISOLATION COST ": " · COSTE DE AISLAMIENTO ",
        "Disconnect S from T with the minimum total isolation cost.": "Desconecta S de T con el coste total mínimo de aislamiento.",
        "Report the selected link IDs in ascending order and the total cost.": "Indica los ID de enlaces seleccionados en orden ascendente y el coste total.",
        "KNOWN-PLAINTEXT CRIB: ": "PISTA DE TEXTO CLARO CONOCIDO: ",
        " (before transposition).": " (antes de la transposición).",
        "INTEGRITY CHECK: weighted character checksum mod 997 = ": "VERIFICACIÓN DE INTEGRIDAD: suma de comprobación ponderada mod 997 = ",
        "Recover the phrase, then verify its checksum before submission.": "Descifra la frase y verifica su suma de comprobación antes de enviarla.",
        "TURN-ORDER LINK: a successful INTERRUPT plants 12 delayed damage.": "ORDEN DE TURNOS: un INTERRUPT exitoso programa 12 puntos de daño retardado.",
        "That damage resolves at the start of the next turn before its action.": "Ese daño se aplica al inicio del siguiente turno, antes de su acción.",
        "Plan the sequence; a delayed strike can finish the Warden before another action.": "Planifica la secuencia; un golpe retardado puede derrotar al Guardián antes de otra acción.",
        "Trace every route from the source; do not assume a node depends on only one incoming edge.": "Sigue todas las rutas desde el origen; no supongas que un nodo depende de una sola conexión entrante.",
        "Temporarily remove the failed edge, then recompute reachability. Alternate routes keep an event supported.": "Retira temporalmente la conexión fallida y vuelve a calcular la alcanzabilidad. Las rutas alternativas pueden mantener respaldado un evento.",
        "Compare reachability before and after removing ": "Compara la alcanzabilidad antes y después de retirar ",
        "Use the known-plaintext crib to verify the repeating-key alignment.": "Usa la pista de texto claro conocido para verificar la alineación de la clave repetitiva.",
        "After reversing every layer, recompute the weighted checksum modulo 997.": "Después de invertir todas las capas, vuelve a calcular la suma de comprobación ponderada módulo 997.",
        "The expected integrity checksum is ": "La suma de comprobación de integridad esperada es ",
        "A cut must block every directed route from S to T, not just one visible path.": "Un corte debe bloquear todas las rutas dirigidas de S a T, no solo una ruta visible.",
        "Compare the total isolation cost of candidate edge sets and verify that no S-to-T route survives.": "Compara el coste total de aislamiento de los conjuntos candidatos y verifica que no quede ninguna ruta de S a T.",
        "Check the two branches and the cross-links before choosing a cut.": "Revisa las dos ramas y las conexiones cruzadas antes de elegir un corte.",
        "Consider whether a successful Interrupt now will resolve as damage before the next action.": "Considera si un Interrupt exitoso ahora aplicará daño antes de la siguiente acción.",
        "The delayed strike resolves before the next turn's response, so order matters.": "El golpe retardado se aplica antes de la respuesta del siguiente turno, así que el orden importa.",
        "Preserve a valid response for the following intent after scheduling the delayed strike.": "Después de programar el golpe retardado, conserva una respuesta válida para la siguiente intención.",
        "Formula: sum(1-based position × Unicode code point); include spaces and punctuation.": "Fórmula: suma de (posición desde 1 × punto de código Unicode); incluye espacios y puntuación."
    },
    "fr": {
        "ASTRAL PARADOX / CAUSAL INTERVENTION": "ASTRAL PARADOX / INTERVENTION CAUSALE",
        "INTERVENTION: the verified edge ": "INTERVENTION : la liaison vérifiée ",
        " fails and is removed.": " échoue et est supprimée.",
        "Which events can no longer be reached from ": "Quels événements ne sont plus accessibles depuis ",
        " through verified records?": " via les relevés vérifiés ?",
        "Enter every affected event ID in ascending order, separated by spaces.": "Saisissez tous les ID concernés par ordre croissant, séparés par des espaces.",
        "FRACTURE / MINIMUM-CUT ISOLATION": "FRACTURE / ISOLEMENT PAR COUPE MINIMALE",
        "Directed links · Source S · Critical node T": "Liaisons orientées · Source S · Nœud critique T",
        " · ISOLATION COST ": " · COÛT D’ISOLEMENT ",
        "Disconnect S from T with the minimum total isolation cost.": "Séparez S de T avec le coût total d’isolement minimal.",
        "Report the selected link IDs in ascending order and the total cost.": "Indiquez les ID des liaisons choisies par ordre croissant, puis le coût total.",
        "KNOWN-PLAINTEXT CRIB: ": "INDICE EN TEXTE CLAIR CONNU : ",
        " (before transposition).": " (avant transposition).",
        "INTEGRITY CHECK: weighted character checksum mod 997 = ": "CONTRÔLE D’INTÉGRITÉ : somme de contrôle pondérée mod 997 = ",
        "Recover the phrase, then verify its checksum before submission.": "Déchiffrez la phrase, puis vérifiez sa somme de contrôle avant l’envoi.",
        "TURN-ORDER LINK: a successful INTERRUPT plants 12 delayed damage.": "ORDRE DES TOURS : un INTERRUPT réussi programme 12 dégâts différés.",
        "That damage resolves at the start of the next turn before its action.": "Ces dégâts sont appliqués au début du tour suivant, avant son action.",
        "Plan the sequence; a delayed strike can finish the Warden before another action.": "Planifiez la séquence ; une frappe différée peut vaincre le Gardien avant une autre action.",
        "Trace every route from the source; do not assume a node depends on only one incoming edge.": "Suivez toutes les routes depuis la source ; ne supposez pas qu’un nœud dépend d’une seule liaison entrante.",
        "Temporarily remove the failed edge, then recompute reachability. Alternate routes keep an event supported.": "Retirez temporairement la liaison défaillante, puis recalculez l’accessibilité. Des itinéraires alternatifs peuvent encore étayer un événement.",
        "Compare reachability before and after removing ": "Comparez l’accessibilité avant et après le retrait de ",
        "Use the known-plaintext crib to verify the repeating-key alignment.": "Utilisez l’indice en texte clair connu pour vérifier l’alignement de la clé répétée.",
        "After reversing every layer, recompute the weighted checksum modulo 997.": "Après avoir inversé chaque couche, recalculez la somme de contrôle pondérée modulo 997.",
        "The expected integrity checksum is ": "La somme de contrôle d’intégrité attendue est ",
        "A cut must block every directed route from S to T, not just one visible path.": "Une coupe doit bloquer toutes les routes orientées de S à T, pas seulement un chemin visible.",
        "Compare the total isolation cost of candidate edge sets and verify that no S-to-T route survives.": "Comparez le coût total d’isolement des ensembles de liaisons candidats et vérifiez qu’aucune route S-T ne subsiste.",
        "Check the two branches and the cross-links before choosing a cut.": "Vérifiez les deux branches et les liaisons croisées avant de choisir une coupe.",
        "Consider whether a successful Interrupt now will resolve as damage before the next action.": "Demandez-vous si un Interrupt réussi maintenant infligera des dégâts avant l’action suivante.",
        "The delayed strike resolves before the next turn's response, so order matters.": "La frappe différée s’applique avant la réponse du tour suivant : l’ordre est donc important.",
        "Preserve a valid response for the following intent after scheduling the delayed strike.": "Après avoir programmé la frappe différée, conservez une réponse valide pour l’intention suivante.",
        "Formula: sum(1-based position × Unicode code point); include spaces and punctuation.": "Formule : somme de (position à partir de 1 × point de code Unicode) ; espaces et ponctuation inclus."
    },
    "de": {
        "ASTRAL PARADOX / CAUSAL INTERVENTION": "ASTRAL PARADOX / KAUSALE INTERVENTION",
        "INTERVENTION: the verified edge ": "INTERVENTION: Die bestätigte Verbindung ",
        " fails and is removed.": " fällt aus und wird entfernt.",
        "Which events can no longer be reached from ": "Welche Ereignisse sind von ",
        " through verified records?": " über bestätigte Aufzeichnungen nicht mehr erreichbar?",
        "Enter every affected event ID in ascending order, separated by spaces.": "Gib alle betroffenen Ereignis-IDs aufsteigend und durch Leerzeichen getrennt ein.",
        "FRACTURE / MINIMUM-CUT ISOLATION": "FRACTURE / MINIMUM-CUT-ISOLIERUNG",
        "Directed links · Source S · Critical node T": "Gerichtete Verbindungen · Quelle S · Kritischer Knoten T",
        " · ISOLATION COST ": " · ISOLIERUNGSKOSTEN ",
        "Disconnect S from T with the minimum total isolation cost.": "Trenne S von T mit den geringstmöglichen gesamten Isolierungskosten.",
        "Report the selected link IDs in ascending order and the total cost.": "Gib die ausgewählten Verbindungs-IDs aufsteigend und die Gesamtkosten an.",
        "KNOWN-PLAINTEXT CRIB: ": "BEKANNTES KLARTEXTMUSTER: ",
        " (before transposition).": " (vor der Transposition).",
        "INTEGRITY CHECK: weighted character checksum mod 997 = ": "INTEGRITÄTSPRÜFUNG: gewichtete Zeichenprüfsumme mod 997 = ",
        "Recover the phrase, then verify its checksum before submission.": "Entschlüssle die Phrase und prüfe vor dem Absenden die Prüfsumme.",
        "TURN-ORDER LINK: a successful INTERRUPT plants 12 delayed damage.": "ZUGREIHENFOLGE: Ein erfolgreicher INTERRUPT setzt 12 verzögerten Schaden fest.",
        "That damage resolves at the start of the next turn before its action.": "Dieser Schaden wird zu Beginn des nächsten Zuges vor dessen Aktion angewendet.",
        "Plan the sequence; a delayed strike can finish the Warden before another action.": "Plane die Reihenfolge; ein verzögerter Treffer kann den Wächter vor der nächsten Aktion besiegen.",
        "Trace every route from the source; do not assume a node depends on only one incoming edge.": "Verfolge alle Wege vom Startpunkt aus; gehe nicht davon aus, dass ein Knoten nur von einer eingehenden Kante abhängt.",
        "Temporarily remove the failed edge, then recompute reachability. Alternate routes keep an event supported.": "Entferne die ausgefallene Kante vorübergehend und berechne die Erreichbarkeit erneut. Alternative Wege können ein Ereignis weiterhin stützen.",
        "Compare reachability before and after removing ": "Vergleiche die Erreichbarkeit vor und nach dem Entfernen von ",
        "Use the known-plaintext crib to verify the repeating-key alignment.": "Nutze das bekannte Klartextmuster, um die Ausrichtung des wiederholten Schlüssels zu prüfen.",
        "After reversing every layer, recompute the weighted checksum modulo 997.": "Berechne nach dem Umkehren aller Ebenen die gewichtete Prüfsumme modulo 997 erneut.",
        "The expected integrity checksum is ": "Die erwartete Integritätsprüfsumme lautet ",
        "A cut must block every directed route from S to T, not just one visible path.": "Ein Schnitt muss alle gerichteten Wege von S nach T blockieren, nicht nur einen sichtbaren Pfad.",
        "Compare the total isolation cost of candidate edge sets and verify that no S-to-T route survives.": "Vergleiche die gesamten Isolierungskosten möglicher Kantensätze und prüfe, dass kein S-T-Weg übrig bleibt.",
        "Check the two branches and the cross-links before choosing a cut.": "Prüfe beide Zweige und die Querverbindungen, bevor du einen Schnitt auswählst.",
        "Consider whether a successful Interrupt now will resolve as damage before the next action.": "Überlege, ob ein erfolgreicher Interrupt jetzt vor der nächsten Aktion Schaden auslöst.",
        "The delayed strike resolves before the next turn's response, so order matters.": "Der verzögerte Treffer wird vor der Reaktion im nächsten Zug angewendet; die Reihenfolge ist daher wichtig.",
        "Preserve a valid response for the following intent after scheduling the delayed strike.": "Bewahre nach dem Planen des verzögerten Treffers eine gültige Reaktion für die nächste Absicht auf.",
        "Formula: sum(1-based position × Unicode code point); include spaces and punctuation.": "Formel: Summe aus (Position ab 1 × Unicode-Codepoint); Leerzeichen und Satzzeichen mitzählen."
    }
}


_CIPHER_MODE_PROMPT_COPY = {
    "vi": {
        "CIPHER WORKBENCH / SIGNAL DECODING": "BÀN GIẢI MÃ / GIẢI MÃ TÍN HIỆU",
        "Key: ": "Khóa: ",
        "Method: 2-rail fence transposition.": "Phương pháp: hoán vị hàng rào 2 hàng.",
        "Reverse the 2-rail fence transposition; enter the exact decoded phrase only.": "Đảo ngược phép hoán vị hàng rào 2 hàng; chỉ nhập chính xác cụm từ đã giải mã.",
        "Repeating-key Vigenere.": "Mã Vigenère dùng khóa lặp.",
        "Undo the Caesar shift; enter the exact decoded phrase only.": "Hoàn tác phép dịch Caesar; chỉ nhập chính xác cụm từ đã giải mã.",
        "Undo the repeating-key Vigenere layer; enter the exact decoded phrase only.": "Đảo ngược lớp Vigenère dùng khóa lặp; chỉ nhập chính xác cụm từ đã giải mã.",
        "A Caesar shift moves every letter by the same signed amount.": "Phép dịch Caesar dịch mọi chữ cái cùng một số bước theo dấu đã cho.",
        "Undo the listed Caesar shift; do not apply a repeating key.": "Hoàn tác phép dịch Caesar được nêu; không dùng khóa lặp.",
        "This is a Caesar-only signal. Reverse the listed shift.": "Đây là tín hiệu chỉ dùng Caesar. Đảo ngược phép dịch được nêu.",
        "Undo the listed Caesar shift to recover the original phrase.": "Hoàn tác phép dịch Caesar được nêu để khôi phục cụm từ gốc.",
        "Use the repeating key to reverse the Vigenere layer and recover the phrase.": "Dùng khóa lặp để đảo ngược lớp Vigenère và khôi phục cụm từ.",
        "Repeat the key over letters only, then reverse the Vigenere shifts.": "Lặp khóa trên các chữ cái בלבד, sau đó đảo ngược phép dịch Vigenère.",
        "Use the key clue to identify the repeating key.": "Dùng manh mối để xác định khóa lặp."
    },
    "ja": {
        "CIPHER WORKBENCH / SIGNAL DECODING": "暗号解析室 / 信号解読",
        "Key: ": "鍵：",
        "Method: 2-rail fence transposition.": "方式：2段レールフェンス転置。",
        "Reverse the 2-rail fence transposition; enter the exact decoded phrase only.": "2段レールフェンス転置を逆順に戻し、復号した語句のみを正確に入力してください。",
        "Repeating-key Vigenere.": "反復鍵ヴィジュネル暗号。",
        "Undo the Caesar shift; enter the exact decoded phrase only.": "シーザーシフトを戻し、復号した語句のみを正確に入力してください。",
        "Undo the repeating-key Vigenere layer; enter the exact decoded phrase only.": "反復鍵ヴィジュネル層を逆変換し、復号した語句のみを正確に入力してください。",
        "A Caesar shift moves every letter by the same signed amount.": "シーザー暗号は、すべての文字を同じ符号付きの量だけ移動します。",
        "Undo the listed Caesar shift; do not apply a repeating key.": "指定されたシーザーシフトを戻してください。反復鍵は使用しません。",
        "This is a Caesar-only signal. Reverse the listed shift.": "これはシーザー暗号のみの信号です。指定されたシフトを逆にしてください。",
        "Undo the listed Caesar shift to recover the original phrase.": "指定されたシーザーシフトを戻して元の語句を復元してください。",
        "Use the repeating key to reverse the Vigenere layer and recover the phrase.": "反復鍵を使ってヴィジュネル層を逆変換し、語句を復元してください。",
        "Repeat the key over letters only, then reverse the Vigenere shifts.": "文字のみに鍵を繰り返し適用し、ヴィジュネルのシフトを逆変換してください。",
        "Use the key clue to identify the repeating key.": "鍵の手掛かりから反復鍵を特定してください。"
    },
    "zh-CN": {
        "CIPHER WORKBENCH / SIGNAL DECODING": "密码工作台 / 信号解码",
        "Key: ": "密钥：",
        "Method: 2-rail fence transposition.": "方法：双轨栅栏换位。",
        "Reverse the 2-rail fence transposition; enter the exact decoded phrase only.": "逆转双轨栅栏换位；只填写准确解出的短语。",
        "Repeating-key Vigenere.": "重复密钥维吉尼亚密码。",
        "Undo the Caesar shift; enter the exact decoded phrase only.": "撤销凯撒位移；只填写准确解出的短语。",
        "Undo the repeating-key Vigenere layer; enter the exact decoded phrase only.": "逆转重复密钥维吉尼亚层；只填写准确解出的短语。",
        "A Caesar shift moves every letter by the same signed amount.": "凯撒位移会让每个字母按相同的带符号步数移动。",
        "Undo the listed Caesar shift; do not apply a repeating key.": "撤销题目给出的凯撒位移；不要使用重复密钥。",
        "This is a Caesar-only signal. Reverse the listed shift.": "这是仅使用凯撒密码的信号。请逆转给定的位移。",
        "Undo the listed Caesar shift to recover the original phrase.": "撤销给定的凯撒位移以恢复原始短语。",
        "Use the repeating key to reverse the Vigenere layer and recover the phrase.": "使用重复密钥逆转维吉尼亚层并恢复短语。",
        "Repeat the key over letters only, then reverse the Vigenere shifts.": "仅对字母重复密钥，然后逆转维吉尼亚位移。",
        "Use the key clue to identify the repeating key.": "根据密钥线索确定重复密钥。"
    },
    "hi": {
        "CIPHER WORKBENCH / SIGNAL DECODING": "सिफर कार्यशाला / संकेत डिकोडिंग",
        "Key: ": "कुंजी: ",
        "Method: 2-rail fence transposition.": "विधि: 2-रेल फेंस ट्रांसपोज़िशन।",
        "Reverse the 2-rail fence transposition; enter the exact decoded phrase only.": "2-रेल फेंस ट्रांसपोज़िशन को उलटें; केवल सटीक डिकोड किया गया वाक्यांश दर्ज करें।",
        "Repeating-key Vigenere.": "दोहराई जाने वाली कुंजी वाला Vigenère।",
        "Undo the Caesar shift; enter the exact decoded phrase only.": "सीज़र शिफ्ट को उलटें; केवल सटीक डिकोड किया गया वाक्यांश दर्ज करें।",
        "Undo the repeating-key Vigenere layer; enter the exact decoded phrase only.": "दोहराई जाने वाली कुंजी वाली Vigenère परत को उलटें; केवल सटीक डिकोड किया गया वाक्यांश दर्ज करें।",
        "A Caesar shift moves every letter by the same signed amount.": "सीज़र शिफ्ट हर अक्षर को समान चिह्नित मात्रा से आगे या पीछे करता है।",
        "Undo the listed Caesar shift; do not apply a repeating key.": "दिए गए सीज़र शिफ्ट को उलटें; दोहराई जाने वाली कुंजी का उपयोग न करें।",
        "This is a Caesar-only signal. Reverse the listed shift.": "यह केवल Caesar वाला संकेत है। दिए गए शिफ्ट को उलटें।",
        "Undo the listed Caesar shift to recover the original phrase.": "मूल वाक्यांश पाने के लिए दिए गए सीज़र शिफ्ट को उलटें।",
        "Use the repeating key to reverse the Vigenere layer and recover the phrase.": "Vigenère परत को उलटने और वाक्यांश पाने के लिए दोहराई जाने वाली कुंजी का उपयोग करें।",
        "Repeat the key over letters only, then reverse the Vigenere shifts.": "कुंजी को केवल अक्षरों पर दोहराएँ, फिर Vigenère शिफ्ट उलटें।",
        "Use the key clue to identify the repeating key.": "दोहराई जाने वाली कुंजी पहचानने के लिए कुंजी संकेत का उपयोग करें।"
    },
    "ko": {
        "CIPHER WORKBENCH / SIGNAL DECODING": "암호 작업대 / 신호 해독",
        "Key: ": "키: ",
        "Method: 2-rail fence transposition.": "방식: 2레일 펜스 전치.",
        "Reverse the 2-rail fence transposition; enter the exact decoded phrase only.": "2레일 펜스 전치를 역순으로 되돌리고 해독된 문구만 정확히 입력하세요.",
        "Repeating-key Vigenere.": "반복 키 비제네르 암호.",
        "Undo the Caesar shift; enter the exact decoded phrase only.": "카이사르 이동을 되돌리고 해독된 문구만 정확히 입력하세요.",
        "Undo the repeating-key Vigenere layer; enter the exact decoded phrase only.": "반복 키 비제네르 계층을 역변환하고 해독된 문구만 정확히 입력하세요.",
        "A Caesar shift moves every letter by the same signed amount.": "카이사르 이동은 모든 문자를 동일한 부호 있는 값만큼 이동시킵니다.",
        "Undo the listed Caesar shift; do not apply a repeating key.": "표시된 카이사르 이동을 되돌리세요. 반복 키는 사용하지 마세요.",
        "This is a Caesar-only signal. Reverse the listed shift.": "카이사르만 사용하는 신호입니다. 표시된 이동을 역으로 적용하세요.",
        "Undo the listed Caesar shift to recover the original phrase.": "원래 문구를 복원하려면 표시된 카이사르 이동을 되돌리세요.",
        "Use the repeating key to reverse the Vigenere layer and recover the phrase.": "반복 키를 사용해 비제네르 계층을 역변환하고 문구를 복원하세요.",
        "Repeat the key over letters only, then reverse the Vigenere shifts.": "문자에만 키를 반복 적용한 다음 비제네르 이동을 역변환하세요.",
        "Use the key clue to identify the repeating key.": "키 단서를 사용해 반복 키를 찾으세요."
    },
    "es": {
        "CIPHER WORKBENCH / SIGNAL DECODING": "MESA DE CIFRADO / DESCIFRADO DE SEÑALES",
        "Key: ": "Clave: ",
        "Method: 2-rail fence transposition.": "Método: transposición de valla de 2 rieles.",
        "Reverse the 2-rail fence transposition; enter the exact decoded phrase only.": "Invierte la transposición de valla de 2 rieles; introduce solo la frase descifrada exacta.",
        "Repeating-key Vigenere.": "Cifrado Vigenère de clave repetida.",
        "Undo the Caesar shift; enter the exact decoded phrase only.": "Deshaz el desplazamiento César; introduce solo la frase descifrada exacta.",
        "Undo the repeating-key Vigenere layer; enter the exact decoded phrase only.": "Invierte la capa Vigenère de clave repetida; introduce solo la frase descifrada exacta.",
        "A Caesar shift moves every letter by the same signed amount.": "Un desplazamiento César mueve todas las letras la misma cantidad con signo.",
        "Undo the listed Caesar shift; do not apply a repeating key.": "Deshaz el desplazamiento César indicado; no uses una clave repetida.",
        "This is a Caesar-only signal. Reverse the listed shift.": "Esta señal solo usa César. Invierte el desplazamiento indicado.",
        "Undo the listed Caesar shift to recover the original phrase.": "Deshaz el desplazamiento César indicado para recuperar la frase original.",
        "Use the repeating key to reverse the Vigenere layer and recover the phrase.": "Usa la clave repetida para invertir la capa Vigenère y recuperar la frase.",
        "Repeat the key over letters only, then reverse the Vigenere shifts.": "Repite la clave solo sobre las letras y después invierte los desplazamientos Vigenère.",
        "Use the key clue to identify the repeating key.": "Usa la pista para identificar la clave repetida."
    },
    "fr": {
        "CIPHER WORKBENCH / SIGNAL DECODING": "ATELIER DE CHIFFREMENT / DÉCODAGE DU SIGNAL",
        "Key: ": "Clé : ",
        "Method: 2-rail fence transposition.": "Méthode : transposition en clôture à 2 rails.",
        "Reverse the 2-rail fence transposition; enter the exact decoded phrase only.": "Inversez la transposition en clôture à 2 rails ; saisissez uniquement la phrase exacte déchiffrée.",
        "Repeating-key Vigenere.": "Chiffrement Vigenère à clé répétée.",
        "Undo the Caesar shift; enter the exact decoded phrase only.": "Annulez le décalage de César ; saisissez uniquement la phrase exacte déchiffrée.",
        "Undo the repeating-key Vigenere layer; enter the exact decoded phrase only.": "Inversez la couche Vigenère à clé répétée ; saisissez uniquement la phrase exacte déchiffrée.",
        "A Caesar shift moves every letter by the same signed amount.": "Un décalage de César déplace chaque lettre de la même quantité signée.",
        "Undo the listed Caesar shift; do not apply a repeating key.": "Annulez le décalage de César indiqué ; n’utilisez pas de clé répétée.",
        "This is a Caesar-only signal. Reverse the listed shift.": "Ce signal utilise uniquement César. Inversez le décalage indiqué.",
        "Undo the listed Caesar shift to recover the original phrase.": "Annulez le décalage de César indiqué pour retrouver la phrase d’origine.",
        "Use the repeating key to reverse the Vigenere layer and recover the phrase.": "Utilisez la clé répétée pour inverser la couche Vigenère et retrouver la phrase.",
        "Repeat the key over letters only, then reverse the Vigenere shifts.": "Répétez la clé sur les lettres uniquement, puis inversez les décalages Vigenère.",
        "Use the key clue to identify the repeating key.": "Utilisez l’indice pour identifier la clé répétée."
    },
    "de": {
        "CIPHER WORKBENCH / SIGNAL DECODING": "CIPHER-WERKBANK / SIGNALENTSCHLÜSSELUNG",
        "Key: ": "Schlüssel: ",
        "Method: 2-rail fence transposition.": "Methode: 2-Schienen-Zickzack-Transposition.",
        "Reverse the 2-rail fence transposition; enter the exact decoded phrase only.": "Mache die 2-Schienen-Zickzack-Transposition rückgängig und gib nur die exakt entschlüsselte Phrase ein.",
        "Repeating-key Vigenere.": "Vigenère-Verschlüsselung mit wiederholtem Schlüssel.",
        "Undo the Caesar shift; enter the exact decoded phrase only.": "Mache die Caesar-Verschiebung rückgängig und gib nur die exakt entschlüsselte Phrase ein.",
        "Undo the repeating-key Vigenere layer; enter the exact decoded phrase only.": "Mache die Vigenère-Schicht mit wiederholtem Schlüssel rückgängig und gib nur die exakt entschlüsselte Phrase ein.",
        "A Caesar shift moves every letter by the same signed amount.": "Bei einer Caesar-Verschiebung wird jeder Buchstabe um denselben vorzeichenbehafteten Wert verschoben.",
        "Undo the listed Caesar shift; do not apply a repeating key.": "Mache die angegebene Caesar-Verschiebung rückgängig; verwende keinen wiederholten Schlüssel.",
        "This is a Caesar-only signal. Reverse the listed shift.": "Dieses Signal verwendet nur Caesar. Kehre die angegebene Verschiebung um.",
        "Undo the listed Caesar shift to recover the original phrase.": "Mache die angegebene Caesar-Verschiebung rückgängig, um die ursprüngliche Phrase wiederherzustellen.",
        "Use the repeating key to reverse the Vigenere layer and recover the phrase.": "Verwende den wiederholten Schlüssel, um die Vigenère-Schicht umzukehren und die Phrase wiederherzustellen.",
        "Repeat the key over letters only, then reverse the Vigenere shifts.": "Wiederhole den Schlüssel nur über Buchstaben und kehre dann die Vigenère-Verschiebungen um.",
        "Use the key clue to identify the repeating key.": "Nutze den Schlüsselhinweis, um den wiederholten Schlüssel zu bestimmen."
    }
}

def localize_arcade_prompt(language: str, value: object) -> str:
    """Translate generated prompt prose while preserving exact puzzle tokens."""
    locale = str(language or "en")
    source = str(value or "")
    if locale == "en":
        return source
    for original, translated in _ANSWER_MODE_COPY.get(locale, {}).items():
        source = source.replace(original, translated)
    for original, translated in _CIPHER_MODE_PROMPT_COPY.get(locale, {}).items():
        source = source.replace(original, translated)
    for original, translated in _ARCHETYPE_PROMPT_COPY.get(locale, {}).items():
        source = source.replace(original, translated)
    for original, translated in _ADDITIONAL_LOCALE_PROMPT_COPY.get(locale, {}).items():
        source = source.replace(original, translated)
    dynamic_locale_templates = {
        "es": {
            "relay": "VENTANA DE RETRANSMISIÓN: ≤ {value} ciclos; suma los retrasos de cada tramo. Solo cuentan las rutas dentro del límite.",
            "phase": "FASE: {phase}; los enlaces coincidentes reciben +{bonus} de carga.",
            "override": "CAMBIO DE RESPUESTA: intercambia las respuestas de {left} y {right}.",
            "counts": "{events} eventos · {records} registros · 4 afirmaciones (1 falsa)",
            "active": "Enlaces activos: {links} · Límite del reactor: {limit}",
        },
        "fr": {
            "relay": "FENÊTRE DE RELAIS : ≤ {value} cycles ; additionnez les délais des segments. Seuls les chemins dans la limite sont valides.",
            "phase": "PHASE : {phase} ; les liaisons de même phase gagnent +{bonus} de charge.",
            "override": "ÉCHANGE DE RÉPONSE : échangez les réponses de {left} et {right}.",
            "counts": "{events} événements · {records} relevés · 4 affirmations (1 fausse)",
            "active": "Liaisons actives : {links} · Limite du réacteur : {limit}",
        },
        "de": {
            "relay": "RELAISFENSTER: ≤ {value} Zyklen; addiere die Verzögerungen aller Kanten. Nur Pfade innerhalb des Grenzwerts zählen.",
            "phase": "PHASE: {phase}; Verbindungen derselben Phase erhalten +{bonus} Last.",
            "override": "REAKTIONSWECHSEL: Tausche die Reaktionen für {left} und {right}.",
            "counts": "{events} Ereignisse · {records} Datensätze · 4 Aussagen (1 falsch)",
            "active": "Aktive Verbindungen: {links} · Reaktorgrenze: {limit}",
        },
    }.get(locale)
    if dynamic_locale_templates:
        claim_copy = {
            "es": "{index}. {left} ocurrió antes que {right}",
            "fr": "{index}. {left} s’est produit avant {right}",
            "de": "{index}. {left} trat vor {right} auf",
        }
        source = re.sub(
            r"(?m)^(\d+)\. (E-\d+) occurred before (E-\d+)$",
            lambda m: claim_copy[locale].format(index=m.group(1), left=m.group(2), right=m.group(3)),
            source,
        )
        source = re.sub(
            r"(?m)^(\d+) events · (\d+) records · 4 claims \(1 false\)$",
            lambda m: dynamic_locale_templates["counts"].format(events=m.group(1), records=m.group(2)),
            source,
        )
        source = re.sub(
            r"(?m)^Active links: (\d+) · Reactor limit: (\d+)$",
            lambda m: dynamic_locale_templates["active"].format(links=m.group(1), limit=m.group(2)),
            source,
        )
        source = re.sub(
            r"(?m)^RELAY WINDOW: ≤ (\d+) cycles; sum edge delays along a path\. Only paths within the window count\.$",
            lambda m: dynamic_locale_templates["relay"].format(value=m.group(1)),
            source,
        )
        source = re.sub(
            r"(?m)^PHASE: ([A-C]); matching links gain \+(\d+)\.$",
            lambda m: dynamic_locale_templates["phase"].format(phase=m.group(1), bonus=m.group(2)),
            source,
        )
        source = re.sub(
            r"(?m)^RESPONSE OVERRIDE: exchange the responses for (CHARGE|GUARD|CHANNEL) and (CHARGE|GUARD|CHANNEL)\.$",
            lambda m: dynamic_locale_templates["override"].format(left=m.group(1), right=m.group(2)),
            source,
        )
        claim_templates = {
            "es": "{left} ocurrió antes que {right}",
            "fr": "{left} s’est produit avant {right}",
            "de": "{left} trat vor {right} auf",
        }
        source = re.sub(
            r"(?m)^(E-\d+) occurred before (E-\d+)$",
            lambda m: claim_templates[locale].format(left=m.group(1), right=m.group(2)),
            source,
        )
        telemetry_templates = {
            "es": "LINK {left} → {right} · CARGA {load} / LÍMITE BUS {cap}",
            "fr": "LINK {left} → {right} · CHARGE {load} / LIMITE BUS {cap}",
            "de": "LINK {left} → {right} · LAST {load} / BUS-GRENZE {cap}",
        }
        phase_suffixes = {"es": " · FASE {phase}", "fr": " · PHASE {phase}", "de": " · PHASE {phase}"}
        def translate_telemetry(match):
            values = {"left": match.group(1), "right": match.group(2), "load": match.group(3), "cap": match.group(4)}
            rendered = telemetry_templates[locale].format(**values)
            if match.group(5):
                rendered += phase_suffixes[locale].format(phase=match.group(5))
            return rendered
        source = re.sub(
            r"(?m)^LINK ([A-Z]) → ([A-Z]) · LOAD (\d+) / BUS CAP (\d+)(?: · PHASE ([A-C]))?$",
            translate_telemetry,
            source,
        )
        protocol_templates = {
            "es": "Protocolo de doctrina codificado: CHARGE={charge}, GUARD={guard}, CHANNEL={channel}. Decodifica cada valor con x = {multiplier} × (y - {offset}) mod 4. Clave de acciones: 0=ATACAR, 1=DEFENDER, 2=HABILIDAD, 3=INTERRUMPIR",
            "fr": "Protocole de doctrine codé : CHARGE={charge}, GUARD={guard}, CHANNEL={channel}. Décodez chaque valeur avec x = {multiplier} × (y - {offset}) mod 4. Clé d’action : 0=ATTAQUER, 1=DÉFENDRE, 2=COMPÉTENCE, 3=INTERROMPRE",
            "de": "Codiertes Doktrinprotokoll: CHARGE={charge}, GUARD={guard}, CHANNEL={channel}. Dekodiere jeden Wert mit x = {multiplier} × (y - {offset}) mod 4. Aktionsschlüssel: 0=ANGRIFF, 1=VERTEIDIGEN, 2=FÄHIGKEIT, 3=UNTERBRECHEN",
        }
        source = re.sub(
            r"Encoded doctrine protocol: CHARGE=(\d+), GUARD=(\d+), CHANNEL=(\d+)\. Decode each value with x = (\d+) × \(y - (\d+)\) mod 4\. Action key: 0=ATTACK, 1=DEFEND, 2=SKILL, 3=INTERRUPT",
            lambda m: protocol_templates[locale].format(
                charge=m.group(1), guard=m.group(2), channel=m.group(3),
                multiplier=m.group(4), offset=m.group(5),
            ),
            source,
        )
    cipher_first_line = _CIPHER_FIRST_LINE_COPY.get(locale)
    if cipher_first_line:
        source = source.replace("First line must contain only the exact decoded archive phrase.", cipher_first_line)
    word_templates = _WORD_LIMIT_TEMPLATES.get(locale)
    def format_word_template(name, match):
        minimum = int(match.group(1))
        if locale == "ja":
            return word_templates[name].format(
                minimum=minimum, minimum_chars=(minimum * 5 + 1) // 2
            )
        if locale == "zh-CN":
            return word_templates[name].format(
                minimum=minimum, minimum_chars=minimum * 3
            )
        return word_templates[name].format(minimum=minimum)
    if word_templates:
        source = re.sub(
            r"Write ([0-9]+)–140 words of explanation; focus on the causal proof, not a retelling\.",
            lambda match: format_word_template("paradox", match),
            source,
        )
        source = re.sub(
            r"Then explain the full chain in ([0-9]+)–140 words, naming every intermediate event\.",
            lambda match: format_word_template("paradox", match),
            source,
        )
        source = re.sub(
            r"Write a ([0-9]+)–140-word proof citing the exact overloaded load and reactor limit, and explaining why every other link is safe\.",
            lambda match: format_word_template("fracture", match),
            source,
        )

        source = re.sub(
            r"Write a ([0-9]+)–140-word proof citing the exact load, global reactor limit and local bus cap, and explaining why every other link is within both limits\.",
            lambda match: format_word_template("fracture_dual", match),
            source,
        )
        source = re.sub(
            r"Then write a ([0-9]+)–140-word proof explaining the recovered key, the intermediate text after reversing Vigenere, and the final Caesar reversal\.",
            lambda match: format_word_template("cipher", match),
            source,
        )
    for original, translated in _RAID_PROTOCOL_COPY.get(locale, {}).items():
        source = source.replace(original, translated)
    causal_copy = _CAUSAL_GRAPH_COPY.get(locale, {})
    for original, translated in causal_copy.items():
        source = source.replace(original, translated)
    if locale in _COUNT_TEMPLATES:
        source = re.sub(
            r"(?m)^(\d+) archive events · (\d+) verified causal records · (\d+) disputed claims \(exactly one is false\)$",
            lambda match: {
                "vi": f"{match.group(1)} sự kiện lưu trữ · {match.group(2)} bản ghi nhân quả đã xác minh · {match.group(3)} mệnh đề cần đối chiếu (chỉ một mệnh đề sai)",
                "ja": f"アーカイブイベント {match.group(1)} 件 · 検証済み因果記録 {match.group(2)} 件 · 検証対象の主張 {match.group(3)} 件（誤りは1件）",
                "zh-CN": f"{match.group(1)} 个档案事件 · {match.group(2)} 条已验证因果记录 · {match.group(3)} 个待核验命题（仅一个错误）",
                "hi": f"{match.group(1)} अभिलेख घटनाएँ · {match.group(2)} सत्यापित कारणात्मक रिकॉर्ड · {match.group(3)} जाँच दावे (केवल एक गलत)",
                "ko": f"기록 사건 {match.group(1)}개 · 검증된 인과 기록 {match.group(2)}개 · 검증할 주장 {match.group(3)}개(오류는 하나)",
            }[locale],
            source,
        )
    for original, translated in _PROMPT_COPY.get(locale, {}).items():
        source = source.replace(original, translated)
    for original, translated in _DYNAMIC_ARCADE_COPY.get(locale, {}).items():
        source = source.replace(original, translated)
    for original, translated in _EXTRA_PROMPT_COPY.get(locale, {}).items():
        source = source.replace(original, translated)
    for original, translated in _ARENA_COPY.get(locale, {}).items():
        source = source.replace(original, translated)
    count_template = _COUNT_TEMPLATES.get(locale)
    if count_template:
        source = re.sub(
            r"(?m)^(\d+) events · (\d+) verified links$",
            lambda match: count_template.format(events=match.group(1), links=match.group(2)),
            source,
        )
    phase_header_templates = {
        "vi": "NHIỄU PHA: PHA KÍCH HOẠT {phase}; liên kết cùng pha tăng tải +{surcharge}.",
        "ja": "位相干渉：アクティブ位相 {phase}；同位相リンクの負荷 +{surcharge}。",
        "zh-CN": "相位干扰：当前相位 {phase}；同相链路负载增加 +{surcharge}。",
        "hi": "चरण हस्तक्षेप: सक्रिय चरण {phase}; समान चरण वाले लिंक का लोड +{surcharge}।",
        "ko": "위상 간섭: 활성 위상 {phase}; 같은 위상 링크 부하 +{surcharge}.",
    }
    phase_header = re.compile(
        r"(?m)^PHASE INTERFERENCE: ACTIVE PHASE ([A-C]); matching links gain \+([0-9]+) load\.$"
    )
    if locale in phase_header_templates:
        source = phase_header.sub(
            lambda match: phase_header_templates[locale].format(
                phase=match.group(1), surcharge=match.group(2)
            ),
            source,
        )
    phase_row_templates = {
        "vi": "LIÊN KẾT {left} → {right} · TẢI {load} / GIỚI HẠN BUS {bus_cap} · PHA {phase}",
        "ja": "リンク {left} → {right} · 負荷 {load} / バス上限 {bus_cap} · 位相 {phase}",
        "zh-CN": "链路 {left} → {right} · 负载 {load} / 母线容量 {bus_cap} · 相位 {phase}",
        "hi": "लिंक {left} → {right} · लोड {load} / बस कैप {bus_cap} · चरण {phase}",
        "ko": "링크 {left} → {right} · 부하 {load} / 버스 용량 {bus_cap} · 위상 {phase}",
    }
    if locale in phase_row_templates:
        source = re.sub(
            r"(?m)^LINK ([A-Z]) → ([A-Z]) · LOAD ([0-9]+) / BUS CAP ([0-9]+) · PHASE ([A-C])$",
            lambda match: phase_row_templates[locale].format(
                left=match.group(1), right=match.group(2),
                load=match.group(3), bus_cap=match.group(4), phase=match.group(5),
            ),
            source,
        )
    link_templates = {
        "vi": "LIÊN KẾT {left} → {right} · TẢI {load} / GIỚI HẠN {limit}",
        "ja": "リンク {left} → {right} · 負荷 {load} / 上限 {limit}",
        "zh-CN": "链路 {left} → {right} · 负载 {load} / 上限 {limit}",
        "hi": "लिंक {left} → {right} · लोड {load} / सीमा {limit}",
        "ko": "링크 {left} → {right} · 부하 {load} / 한도 {limit}",
    }
    link_template = link_templates.get(locale)
    if link_template:
        source = re.sub(
            r"(?m)^LINK ([A-Z]) → ([A-Z]) · LOAD ([0-9]+) / LIMIT ([0-9]+)$",
            lambda match: link_template.format(
                left=match.group(1), right=match.group(2),
                load=match.group(3), limit=match.group(4),
            ),
            source,
        )
        bus_link_templates = {
            "vi": "LIÊN KẾT {left} → {right} · TẢI {load} / GIỚI HẠN BUS {bus_cap}",
            "ja": "リンク {left} → {right} · 負荷 {load} / バス上限 {bus_cap}",
            "zh-CN": "链路 {left} → {right} · 负载 {load} / 母线容量 {bus_cap}",
            "hi": "लिंक {left} → {right} · लोड {load} / बस कैप {bus_cap}",
            "ko": "링크 {left} → {right} · 부하 {load} / 버스 용량 {bus_cap}",
        }
        source = re.sub(
            r"(?m)^LINK ([A-Z]) → ([A-Z]) · LOAD ([0-9]+) / BUS CAP ([0-9]+)$",
            lambda match: bus_link_templates[locale].format(
                left=match.group(1), right=match.group(2),
                load=match.group(3), bus_cap=match.group(4),
            ),
            source,
        )
    relation_template = _RELATION_TEMPLATES.get(locale)
    if relation_template:
        source = re.sub(
            r"(?m)^(\d+)\. (E-\d+) occurred before (E-\d+)$",
            lambda match: f"{match.group(1)}. " + relation_template.format(
                left=match.group(2), right=match.group(3)
            ),
            source,
        )
        source = re.sub(
            r"(?m)^• (E-\d+) precedes (E-\d+)$",
            lambda match: "• " + relation_template.format(
                left=match.group(1), right=match.group(2)
            ),
            source,
        )
    route_crib_templates = {
        "vi": "MẪU TUYẾN: {count} chữ cái đầu sau Vigenère/Caesar và trước phép hoán vị là {crib}.",
        "ja": "ルート手掛かり：ヴィジュネル／シーザー処理後、転置前の先頭{count}文字は{crib}です。",
        "zh-CN": "路线线索：维吉尼亚/凯撒处理后、换位前的前{count}个字母为{crib}。",
        "hi": "रूट संकेत: Vigenère/Caesar के बाद और ट्रांसपोज़िशन से पहले के पहले {count} अक्षर {crib} हैं。",
        "ko": "경로 단서: 비제네르/시저 처리 후 전치 전 첫 {count}개 문자는 {crib}입니다.",
        "es": "PISTA DE RUTA: las primeras {count} letras tras Vigenère/César y antes de la transposición son {crib}.",
        "fr": "INDICE DE PARCOURS : les {count} premières lettres après Vigenère/César et avant la transposition sont {crib}.",
        "de": "ROUTENHINWEIS: Die ersten {count} Buchstaben nach Vigenère/Caesar und vor der Transposition lauten {crib}.",
    }
    if locale in route_crib_templates:
        source = re.sub(
            r"(?m)^ROUTE CRIB: the first (\d+) letters after Vigenere/Caesar, before transposition, are ([A-Z]+)\.$",
            lambda match: route_crib_templates[locale].format(
                count=match.group(1), crib=match.group(2)
            ),
            source,
        )
    for original, translated in _COMPACT_RULE_COPY.get(locale, {}).items():
        source = source.replace(original, translated)
    for original, translated in _RAID_INITIATE_COPY.get(locale, {}).items():
        source = source.replace(original, translated)

    submit_templates = {
        "vi": "Nộp {claim}; giải thích tải gốc, tải hiệu dụng và cả hai giới hạn.",
        "ja": "{claim} を提出し、元の負荷・実効負荷・両方の上限を説明してください。",
        "zh-CN": "提交 {claim}，并说明原始负载、有效负载和两个上限。",
        "hi": "{claim} जमा करें; मूल और प्रभावी लोड तथा दोनों सीमाएँ समझाएँ।",
        "ko": "{claim}를 제출하고 원래 부하, 유효 부하 및 두 한도를 설명하세요.",
    }
    if locale in submit_templates:
        source = re.sub(
            r"(?m)^Submit (.+); justify raw/effective load and both limits\.$",
            lambda match: submit_templates[locale].format(claim=match.group(1)),
            source,
        )
    compact_count = {
        "vi": "{events} sự kiện · {records} bản ghi · 4 mệnh đề (1 sai)",
        "ja": "イベント {events} 件 · 記録 {records} 件 · 主張4件（誤りは1件）",
        "zh-CN": "{events} 个事件 · {records} 条记录 · 4 个命题（1 个错误）",
        "hi": "{events} घटनाएँ · {records} रिकॉर्ड · 4 दावे (1 गलत)",
        "ko": "사건 {events}개 · 기록 {records}개 · 주장 4개(오류 1개)",
    }
    if locale in compact_count:
        source = re.sub(
            r"(?m)^(\d+) events · (\d+) records · 4 claims \(1 false\)$",
            lambda match: compact_count[locale].format(
                events=match.group(1), records=match.group(2)
            ),
            source,
        )
    relay_templates = {
        "vi": "CỬA SỔ TRUYỀN DẪN: ≤ {window} chu kỳ; cộng độ trễ các cạnh trên đường đi. Chỉ đường đi trong giới hạn mới hợp lệ.",
        "ja": "中継ウィンドウ：≤ {window} サイクル。経路上の遅延を合計し、上限内の経路のみ有効です。",
        "zh-CN": "中继窗口：≤ {window} 个周期；累加路径边延迟，只有窗口内的路径有效。",
        "hi": "रिले विंडो: ≤ {window} चक्र; मार्ग के किनारों की देरी जोड़ें। केवल सीमा के भीतर का मार्ग मान्य है।",
        "ko": "릴레이 창: ≤ {window} 사이클. 경로의 지연을 합산하며 한도 내 경로만 유효합니다.",
    }
    if locale in relay_templates:
        source = re.sub(
            r"(?m)^RELAY WINDOW: ≤ (\d+) cycles; sum edge delays along a path\. Only paths within the window count\.$",
            lambda match: relay_templates[locale].format(window=match.group(1)),
            source,
        )
    phase_templates = {
        "vi": "PHA: {phase}; liên kết cùng pha tăng tải +{bonus}.",
        "ja": "位相：{phase}；同位相リンクの負荷 +{bonus}。",
        "zh-CN": "相位：{phase}；同相链路负载增加 +{bonus}。",
        "hi": "चरण: {phase}; समान चरण वाले लिंक का लोड +{bonus}।",
        "ko": "위상: {phase}; 같은 위상 링크 부하 +{bonus}.",
    }
    if locale in phase_templates:
        source = re.sub(
            r"(?m)^PHASE: ([A-C]); matching links gain \+(\d+)\.$",
            lambda match: phase_templates[locale].format(
                phase=match.group(1), bonus=match.group(2)
            ),
            source,
        )
    override_templates = {
        "vi": "ĐỔI PHẢN ỨNG: hoán đổi cách đáp trả {left} và {right}.",
        "ja": "対応変更：{left} と {right} の対応アクションを入れ替えます。",
        "zh-CN": "应对置换：交换 {left} 和 {right} 的响应动作。",
        "hi": "प्रतिक्रिया बदलाव: {left} और {right} की प्रतिक्रियाएँ बदलें।",
        "ko": "대응 변경: {left}와 {right}의 대응 행동을 서로 바꾸세요.",
    }
    if locale in override_templates:
        source = re.sub(
            r"(?m)^RESPONSE OVERRIDE: exchange the responses for (CHARGE|GUARD|CHANNEL) and (CHARGE|GUARD|CHANNEL)\.$",
            lambda match: override_templates[locale].format(
                left=match.group(1), right=match.group(2)
            ),
            source,
        )
    explain_templates = {
        "vi": "Giải thích trong {minimum}–70 tiếng (tách bằng dấu cách); nêu từng mắt xích.",
        "ja": "各中継点を示し、{minimum_chars}～175文字で説明してください。",
        "zh-CN": "请在 {minimum_chars}–210 字内说明，并列出每个中继点。",
        "hi": "{minimum}–70 शब्दों में समझाएँ और हर मध्यवर्ती बिंदु बताएँ।",
        "ko": "{minimum}~70단어로 설명하고 각 중계 지점을 명시하세요.",
    }
    if locale in explain_templates:
        source = re.sub(
            r"Explain in (\d+)–70 words; name each relay\.",
            lambda match: explain_templates[locale].format(
                minimum=match.group(1),
                minimum_chars=(
                    (int(match.group(1)) * 5 + 1) // 2 if locale == "ja"
                    else int(match.group(1)) * 3 if locale == "zh-CN"
                    else match.group(1)
                ),
            ),
            source,
        )
    short_proof_templates = {
        "vi": "Giải thích trong {minimum}–70 tiếng (tách bằng dấu cách).",
        "ja": "{minimum_chars}～175文字で説明してください。",
        "zh-CN": "请在 {minimum_chars}–210 字内说明。",
        "hi": "{minimum}–70 शब्दों में समझाएँ।",
        "ko": "{minimum}~70단어로 설명하세요.",
    }
    if locale in short_proof_templates:
        source = re.sub(
            r"Explain in (\d+)–70 words\.",
            lambda match: short_proof_templates[locale].format(
                minimum=match.group(1),
                minimum_chars=(
                    (int(match.group(1)) * 5 + 1) // 2 if locale == "ja"
                    else int(match.group(1)) * 3 if locale == "zh-CN"
                    else match.group(1)
                ),
            ),
            source,
        )
        source = re.sub(
            r"Explain the key, intermediate text and final reversal in (\d+)–70 words\.",
            lambda match: short_proof_templates[locale].format(
                minimum=match.group(1),
                minimum_chars=(
                    (int(match.group(1)) * 5 + 1) // 2 if locale == "ja"
                    else int(match.group(1)) * 3 if locale == "zh-CN"
                    else match.group(1)
                ),
            ),
            source,
        )
    return source


_ARCADE_ACTION_GUIDES = {
    "en": {
        "memory_direct": "HOW TO PLAY — ASTRAL PARADOX\nGoal: identify the one claim that contradicts the verified cause-and-effect records.\n1. Read the records and the task wording. Follow the exact answer format requested in the prompt.\n2. Press Written Answer, then enter the false claim. Add a proof path only when the prompt asks for one.",
        "memory_select": "HOW TO PLAY — ASTRAL PARADOX\nGoal: find the claim contradicted by the verified records.\n1. Choose a claim from the dropdown. Use Timeline or Inspect Claim to check its evidence.\n2. Pin Claim on two claims, then press Compare Pinned. If the pair is wrong, unpin one and inspect another.\n3. When comparison is accepted, press Written Answer and follow the exact format in the prompt.",
        "fracture_minimum_cut": "HOW TO PLAY — GEODE: FRACTURE\nGoal: disconnect every directed route from source S to critical node T with the lowest possible total isolation cost.\n1. Read the directed links and their individual isolation costs. Choose a set of links that blocks every S-to-T route.\n2. Press Written Diagnosis and enter the selected link IDs in ascending order, followed by the total cost (for example: L2 L4 17). Do not add extra proof unless the prompt asks for it.",
        "fracture_simple": "HOW TO PLAY — GEODE: FRACTURE\nGoal: answer the small scan task shown in the prompt. At Initiate, compare LOAD with the single reactor limit; a value above it is overloaded, while equality is safe.\n1. For an overload scan, enter the link ID only (for example, LINK C).\n2. For a marked-link check, inspect PROBE LINK and answer SAFE or OVERLOADED.\n3. Press Written Diagnosis and enter only what that task asks for.",
        "fracture_probe": "HOW TO PLAY — GEODE: FRACTURE\n1. Read the PROBE LINK named in the prompt.\n2. Compare its LOAD with the displayed limit. Above the limit = OVERLOADED; at or below = SAFE.\n3. Press Written Diagnosis and enter SAFE or OVERLOADED only.",
        "fracture_advanced_pc": "HOW TO PLAY — GEODE: FRACTURE\nGoal: isolate the only overloaded link, connect every safe link, align the misdirected node, then submit the diagnosis.\n1. Select a link from the dropdown and press Inspect Crystal to read its load and limits.\n2. Select the overloaded link and press Isolate. Select each safe link and press Connect.\n3. Select the misaligned node and press Rotate until its angle matches the target.\n4. Press Stabilize, then Simulate. When the simulation passes, press Written Diagnosis and follow the prompt's answer format.",
        "fracture_advanced_phone": "HOW TO PLAY — GEODE: FRACTURE\nGoal: isolate the overloaded link, connect all safe links, align the misdirected node, then submit the diagnosis.\n1. Choose a link in the dropdown and press Inspect Crystal to read its values.\n2. Select the overloaded link and press Isolate. Select each safe link and press Connect.\n3. Select the misaligned node and press Rotate until its angle matches the target.\n4. Press Simulate. Phone Mode performs the stabilization check during simulation. After it passes, press Written Diagnosis and follow the prompt.",
        "cipher_easy": "HOW TO PLAY — ASTRAL CIPHER\nGoal: recover the exact original phrase from the ciphertext.\n1. The prompt tells you the cipher method and shows the shift or key. Reverse that one transformation; do not guess another method.\n2. Press Transform, then Validate. If the checksum passes, press Submit and enter the recovered phrase exactly.",
        "cipher_advanced_pc": "HOW TO PLAY — ASTRAL CIPHER\nGoal: recover the exact original phrase and pass the checksum.\n1. Press Key Lab and enter the recovered key (and route count if requested).\n2. Press Transform. Frequency, Pattern and Compare are optional analysis tools.\n3. Press Validate. After the checksum passes, press Submit and enter the exact decoded phrase.",
        "cipher_advanced_phone": "HOW TO PLAY — ASTRAL CIPHER\nGoal: recover the exact original phrase and pass the checksum.\n1. Press Key Lab and enter the recovered key (and route count if requested). On Phone Mode, this also runs the transform.\n2. If the prompt supplies the key directly, press Transform instead.\n3. Press Validate. After it passes, press Submit and enter the exact decoded phrase.",
        "raid_easy": "HOW TO PLAY — ASTRAL RAID\nGoal: defeat the Warden while keeping your party alive.\n1. Read the current intent and the BEGINNER KEY in the prompt. Use the action shown beside that intent.\n2. Choose Defend, Skill or Interrupt as indicated. If the key says ATTACK, press Target first, then Attack.\n3. Press Confirm Turn. Repeat for the next intent. Coordinate is optional; two correct strikes can win at Initiate.",
        "raid_advanced": "HOW TO PLAY — ASTRAL RAID\nGoal: defeat the Warden before your party runs out of integrity.\n1. Read the current intent, doctrine directive and any response override in the prompt. Use the matching action.\n2. If you choose Attack during GUARD, press Target first. Skill spends energy; keep enough for turns that require it.\n3. Press Confirm Turn after selecting an action. Repeat for all three turns. Scout and Coordinate are optional support actions.",
    },
    "vi": {
        "memory_direct": "CÁCH CHƠI — NGHỊCH LÝ NHÂN QUẢ\nMục tiêu: tìm mệnh đề duy nhất mâu thuẫn với các bản ghi nhân quả đã xác minh.\n1. Đọc dữ kiện và yêu cầu của đề. Làm đúng định dạng câu trả lời mà đề chỉ định.\n2. Bấm Trả lời bằng văn bản rồi nhập mệnh đề sai. Chỉ thêm đường chứng minh khi đề yêu cầu.",
        "memory_select": "CÁCH CHƠI — NGHỊCH LÝ NHÂN QUẢ\nMục tiêu: tìm mệnh đề bị các bản ghi đã xác minh bác bỏ.\n1. Chọn một mệnh đề trong menu. Dùng Dòng thời gian hoặc Xem mệnh đề để kiểm tra bằng chứng.\n2. Ghim mệnh đề thứ nhất và thứ hai bằng Ghim mệnh đề, sau đó bấm So sánh mục đã ghim. Nếu cặp này sai, bỏ ghim một mục và kiểm tra mục khác.\n3. Khi so sánh được chấp nhận, bấm Trả lời bằng văn bản và làm đúng định dạng trong đề.",
        "fracture_minimum_cut": "CÁCH CHƠI — GEODE: FRACTURE\nMục tiêu: chặn mọi đường đi có hướng từ nguồn S đến nút đích T với tổng chi phí cô lập thấp nhất.\n1. Đọc các liên kết có hướng và chi phí cô lập của từng liên kết. Chọn một nhóm liên kết sao cho mọi đường S đến T đều bị chặn.\n2. Bấm Chẩn đoán bằng văn bản, nhập mã các liên kết theo thứ tự tăng dần rồi đến tổng chi phí (ví dụ: L2 L4 17). Không thêm giải thích nếu đề không yêu cầu.",
        "fracture_simple": "CÁCH CHƠI — GEODE: FRACTURE\nMục tiêu: trả lời phép kiểm tra ngắn trong đề. Ở Initiate, so sánh LOAD với một giới hạn lò phản ứng; lớn hơn giới hạn là quá tải, bằng giới hạn vẫn an toàn.\n1. Nếu đề yêu cầu tìm liên kết quá tải, chỉ nhập mã liên kết (ví dụ LINK C).\n2. Nếu đề đánh dấu một liên kết, xem PROBE LINK rồi trả lời SAFE hoặc OVERLOADED.\n3. Bấm Chẩn đoán bằng văn bản và chỉ nhập đúng điều đề hỏi.",
        "fracture_probe": "CÁCH CHƠI — GEODE: FRACTURE\n1. Đọc mã PROBE LINK trong đề.\n2. So sánh LOAD của liên kết đó với giới hạn hiển thị. Vượt giới hạn = OVERLOADED; bằng hoặc thấp hơn = SAFE.\n3. Bấm Chẩn đoán bằng văn bản và chỉ nhập SAFE hoặc OVERLOADED.",
        "fracture_advanced_pc": "CÁCH CHƠI — GEODE: FRACTURE\nMục tiêu: cô lập liên kết quá tải duy nhất, nối mọi liên kết an toàn, căn chỉnh nút bị lệch rồi nộp chẩn đoán.\n1. Chọn một liên kết trong menu và bấm Kiểm tra tinh thể để xem tải cùng các giới hạn.\n2. Chọn liên kết quá tải rồi bấm Cô lập. Chọn từng liên kết an toàn rồi bấm Kết nối.\n3. Chọn nút lệch và bấm Xoay đến khi góc hiện tại khớp góc mục tiêu.\n4. Bấm Ổn định, sau đó Mô phỏng. Khi mô phỏng thành công, bấm Chẩn đoán bằng văn bản và làm theo định dạng đề yêu cầu.",
        "fracture_advanced_phone": "CÁCH CHƠI — GEODE: FRACTURE\nMục tiêu: cô lập liên kết quá tải, nối mọi liên kết an toàn, căn chỉnh nút bị lệch rồi nộp chẩn đoán.\n1. Chọn liên kết trong menu và bấm Kiểm tra tinh thể để xem số liệu.\n2. Chọn liên kết quá tải rồi bấm Cô lập. Chọn từng liên kết an toàn rồi bấm Kết nối.\n3. Chọn nút lệch và bấm Xoay đến khi góc khớp mục tiêu.\n4. Bấm Mô phỏng. Chế độ Điện thoại tự kiểm tra ổn định trong bước này. Khi mô phỏng thành công, bấm Chẩn đoán bằng văn bản và làm theo đề.",
        "cipher_easy": "CÁCH CHƠI — ASTRAL CIPHER\nMục tiêu: khôi phục chính xác cụm từ gốc từ bản mã.\n1. Đề cho biết phương pháp và hiển thị độ dịch hoặc khóa. Đảo ngược đúng một phép biến đổi đó, không tự đoán thêm phương pháp khác.\n2. Bấm Giải biến đổi, rồi Xác thực. Nếu mã kiểm tra đạt, bấm Nộp và nhập chính xác cụm từ đã giải mã.",
        "cipher_advanced_pc": "CÁCH CHƠI — ASTRAL CIPHER\nMục tiêu: khôi phục cụm từ gốc và vượt qua mã kiểm tra.\n1. Bấm Phòng khóa và nhập khóa đã tìm được (kèm số đường nếu được hỏi).\n2. Bấm Giải biến đổi. Tần suất, Mẫu ký tự và So sánh là công cụ phân tích tùy chọn.\n3. Bấm Xác thực. Khi mã kiểm tra đạt, bấm Nộp và nhập chính xác cụm từ đã giải mã.",
        "cipher_advanced_phone": "CÁCH CHƠI — ASTRAL CIPHER\nMục tiêu: khôi phục cụm từ gốc và vượt qua mã kiểm tra.\n1. Bấm Phòng khóa và nhập khóa đã tìm được (kèm số đường nếu được hỏi). Trên điện thoại, bước này đồng thời giải biến đổi.\n2. Nếu đề cung cấp sẵn khóa, bấm Giải biến đổi.\n3. Bấm Xác thực. Khi đạt, bấm Nộp và nhập chính xác cụm từ đã giải mã.",
        "raid_easy": "CÁCH CHƠI — ASTRAL RAID\nMục tiêu: đánh bại Warden và giữ cho đội của bạn sống sót.\n1. Đọc ý định hiện tại và bảng phản ứng trong đề. Chọn đúng hành động được ghi bên cạnh từng ý định.\n2. Chọn Phòng thủ, Kỹ năng hoặc Ngắt quãng theo bảng phản ứng. Nếu bảng yêu cầu Tấn công, bấm Mục tiêu trước rồi mới bấm Tấn công.\n3. Bấm Xác nhận lượt. Lặp lại với ý định tiếp theo. Phối hợp là tùy chọn; Initiate có thể thắng sau hai đòn đúng.",
        "raid_advanced": "CÁCH CHƠI — ASTRAL RAID\nMục tiêu: hạ Warden trước khi đội bạn hết HP.\n1. Đọc ý định hiện tại, chỉ thị chiến thuật và mọi quy tắc đổi phản ứng trong đề. Chọn hành động tương ứng.\n2. Nếu chọn Tấn công ở lượt GUARD, bấm Mục tiêu trước. Kỹ năng tiêu hao năng lượng; hãy giữ đủ năng lượng cho lượt cần dùng.\n3. Chọn hành động rồi bấm Xác nhận lượt. Lặp lại đủ ba lượt. Trinh sát và Phối hợp là thao tác hỗ trợ tùy chọn.",
    },
    "ja": {
        "memory_direct": "遊び方 — ASTRAL PARADOX\n目標：検証済みの因果記録と矛盾する唯一の主張を見つけます。\n1. 記録と問題文を読み、指定された回答形式に従います。\n2. 記述式回答を押して誤った主張を入力します。証明経路は問題で求められた場合のみ追加します。",
        "memory_select": "遊び方 — ASTRAL PARADOX\n目標：検証済み記録によって否定される主張を見つけます。\n1. メニューから主張を選び、タイムラインまたは主張を確認で証拠を調べます。\n2. 2つの主張をピン留めして比較を押します。組み合わせが違う場合は片方を外し、別の主張を調べます。\n3. 比較が通ったら記述式回答を押し、問題の形式どおりに入力します。",
        "fracture_minimum_cut": "遊び方 — GEODE: FRACTURE\n目標：始点Sから重要ノードTへのすべての有向経路を、合計隔離コストが最小になるように遮断します。\n1. 有向リンクと各リンクの隔離コストを読みます。SからTへのすべての経路を遮断できるリンク集合を選びます。\n2. 記述式診断を押し、リンクIDを昇順で入力し、その後に合計コストを入力します（例：L2 L4 17）。問題で求められない限り追加説明は不要です。",
        "fracture_simple": "遊び方 — GEODE: FRACTURE\n目標：問題に表示された簡単なスキャンに答えます。InitiateではLOADを1つのリアクター上限と比較します。上限を超えると過負荷、上限と同じ値は安全です。\n1. 過負荷リンクを探す問題では、リンクIDだけを入力します（例：LINK C）。\n2. 指定リンクの確認ではPROBE LINKを見てSAFEまたはOVERLOADEDと答えます。\n3. 記述式診断を押し、問題で求められた答えだけを入力します。",
        "fracture_probe": "遊び方 — GEODE: FRACTURE\n1. 問題に書かれたPROBE LINKを確認します。\n2. そのリンクのLOADを表示上限と比較します。上限超過はOVERLOADED、上限以下はSAFEです。\n3. 記述式診断を押し、SAFEまたはOVERLOADEDだけを入力します。",
        "fracture_advanced_pc": "遊び方 — GEODE: FRACTURE\n目標：唯一の過負荷リンクを隔離し、安全なリンクをすべて接続し、ずれたノードを調整して診断を提出します。\n1. メニューからリンクを選び、クリスタルを調査で負荷と上限を確認します。\n2. 過負荷リンクを選んで隔離し、安全なリンクを1つずつ選んで接続します。\n3. ずれたノードを選び、現在角度が目標角度と一致するまで回転します。\n4. 安定化を押してからシミュレーションを押します。成功したら記述式診断を押し、問題の形式に従います。",
        "fracture_advanced_phone": "遊び方 — GEODE: FRACTURE\n目標：過負荷リンクを隔離し、安全なリンクをすべて接続し、ずれたノードを調整して診断を提出します。\n1. メニューからリンクを選び、クリスタルを調査で数値を確認します。\n2. 過負荷リンクを選んで隔離し、安全なリンクを1つずつ選んで接続します。\n3. ずれたノードを選び、目標角度に合うまで回転します。\n4. シミュレーションを押します。スマホモードではこの操作中に安定性も確認されます。成功したら記述式診断を押します。",
        "cipher_easy": "遊び方 — ASTRAL CIPHER\n目標：暗号文から元のフレーズを正確に復元します。\n1. 問題に暗号方式とシフト量または鍵が表示されています。その1つの変換だけを逆にします。\n2. 変換を押してから検証を押します。チェックサムに合格したら提出を押し、復元したフレーズを正確に入力します。",
        "cipher_advanced_pc": "遊び方 — ASTRAL CIPHER\n目標：元のフレーズを復元し、チェックサムに合格します。\n1. キーラボを押し、見つけた鍵（必要な場合はレール数も）を入力します。\n2. 変換を押します。頻度、パターン、比較は任意の分析ツールです。\n3. 検証を押し、合格したら提出を押して復元したフレーズを正確に入力します。",
        "cipher_advanced_phone": "遊び方 — ASTRAL CIPHER\n目標：元のフレーズを復元し、チェックサムに合格します。\n1. キーラボを押し、見つけた鍵（必要な場合はレール数も）を入力します。スマホモードでは変換も実行されます。\n2. 問題に鍵が示されている場合は変換を押します。\n3. 検証を押します。合格したら提出を押して復元したフレーズを正確に入力します。",
        "raid_easy": "遊び方 — ASTRAL RAID\n目標：パーティーを生存させたままウォーデンを倒します。\n1. 現在の意図と問題文の初心者向け対応表を読み、その意図に対応する行動を選びます。\n2. 対応表が攻撃を示す場合は、先にターゲットを押してから攻撃します。それ以外は対応する防御、スキル、中断を選びます。\n3. ターン確定を押し、次の意図でも繰り返します。連携は任意です。Initiateでは正しい攻撃2回で勝てます。",
        "raid_advanced": "遊び方 — ASTRAL RAID\n目標：パーティーのHPが尽きる前にウォーデンを倒します。\n1. 現在の意図、ドクトリン指示、応答変更ルールを読み、対応する行動を選びます。\n2. GUARD中に攻撃する場合は先にターゲットを押します。スキルはエネルギーを消費するため、必要なターンに備えます。\n3. 行動を選んでターン確定を押します。3ターン繰り返します。偵察と連携は任意です。",
    },
    "zh-CN": {
        "memory_direct": "玩法说明 — ASTRAL PARADOX\n目标：找出唯一一条与已验证因果记录矛盾的说法。\n1. 阅读记录和题目要求，严格按题目指定的格式回答。\n2. 点击书面作答，输入错误的说法。只有题目要求时才附上证明路径。",
        "memory_select": "玩法说明 — ASTRAL PARADOX\n目标：找出被已验证记录推翻的说法。\n1. 从下拉菜单选择一条说法，使用时间线或查看说法检查证据。\n2. 用固定说法固定两条，再点击比较已固定项。如果这组不正确，取消其中一条并检查其他说法。\n3. 比较通过后，点击书面作答并按题目要求的格式填写。",
        "fracture_minimum_cut": "玩法说明 — GEODE: FRACTURE\n目标：以最低的总隔离成本，切断从源点 S 到关键节点 T 的所有有向路径。\n1. 阅读所有有向链路及其单独隔离成本。选择一组能够阻断所有 S 到 T 路径的链路。\n2. 点击书面诊断，按升序输入所选链路编号，最后输入总成本（例如：L2 L4 17）。除非题目要求，否则不要额外写证明。",
        "fracture_simple": "玩法说明 — GEODE: FRACTURE\n目标：回答题目中的简单扫描任务。Initiate 难度只需将 LOAD 与唯一反应堆上限比较；超过上限才算过载，等于上限仍然安全。\n1. 若题目要求找过载链路，只输入链路编号（例如 LINK C）。\n2. 若题目指定了链路，查看 PROBE LINK 并回答 SAFE 或 OVERLOADED。\n3. 点击书面诊断，只填写题目要求的内容。",
        "fracture_probe": "玩法说明 — GEODE: FRACTURE\n1. 查看题目标出的 PROBE LINK。\n2. 将该链路的 LOAD 与显示的上限比较。超过上限 = OVERLOADED；等于或低于 = SAFE。\n3. 点击书面诊断，只输入 SAFE 或 OVERLOADED。",
        "fracture_advanced_pc": "玩法说明 — GEODE: FRACTURE\n目标：隔离唯一过载链路，连接所有安全链路，校准偏移节点，然后提交诊断。\n1. 从下拉菜单选择链路，点击检查晶体查看负载和限制。\n2. 选择过载链路并点击隔离。逐个选择安全链路并点击连接。\n3. 选择角度错误的节点，点击旋转，直到当前角度与目标角度一致。\n4. 点击稳定，再点击模拟。模拟通过后，点击书面诊断并按题目格式填写。",
        "fracture_advanced_phone": "玩法说明 — GEODE: FRACTURE\n目标：隔离过载链路，连接所有安全链路，校准偏移节点，然后提交诊断。\n1. 从下拉菜单选择链路，点击检查晶体查看数据。\n2. 选择过载链路并点击隔离。逐个选择安全链路并点击连接。\n3. 选择角度错误的节点，点击旋转，直到角度与目标一致。\n4. 点击模拟。手机模式会在模拟时自动检查稳定性。通过后点击书面诊断并按题目要求填写。",
        "cipher_easy": "玩法说明 — ASTRAL CIPHER\n目标：从密文中准确还原原始短语。\n1. 题目会告诉你加密方法并显示位移量或密钥。只逆转这一层变换，不要猜测其他方法。\n2. 点击变换，再点击验证。校验通过后点击提交，并准确输入还原出的短语。",
        "cipher_advanced_pc": "玩法说明 — ASTRAL CIPHER\n目标：还原原始短语并通过校验。\n1. 点击密钥实验室，输入找到的密钥（若询问，也要填写轨道数量）。\n2. 点击变换。频率、模式和对比都是可选分析工具。\n3. 点击验证。通过后点击提交，并准确输入解密短语。",
        "cipher_advanced_phone": "玩法说明 — ASTRAL CIPHER\n目标：还原原始短语并通过校验。\n1. 点击密钥实验室，输入找到的密钥（若询问，也要填写轨道数量）。手机模式会同时执行变换。\n2. 如果题目直接给出密钥，则点击变换。\n3. 点击验证。通过后点击提交，并准确输入解密短语。",
        "raid_easy": "玩法说明 — ASTRAL RAID\n目标：击败 Warden，同时保证队伍存活。\n1. 阅读当前意图和题目中的入门应对表，选择该意图对应的行动。\n2. 如果应对表要求攻击，先点击目标，再点击攻击；其他情况按应对表选择防御、技能或打断。\n3. 点击确认回合，然后处理下一个意图。协同是可选操作；Initiate 难度两次正确攻击即可获胜。",
        "raid_advanced": "玩法说明 — ASTRAL RAID\n目标：在队伍生命值耗尽前击败 Warden。\n1. 阅读当前意图、战术指令和任何响应交换规则，选择匹配的行动。\n2. GUARD 回合若要攻击，先点击目标。技能会消耗能量，请为需要技能的回合留出能量。\n3. 选择行动后点击确认回合，完成三个回合。侦察和协同是可选辅助操作。",
    },
    "hi": {
        "memory_direct": "कैसे खेलें — ASTRAL PARADOX\nलक्ष्य: सत्यापित कारणात्मक रिकॉर्ड से टकराने वाले एकमात्र दावे को पहचानें।\n1. रिकॉर्ड और प्रश्न पढ़ें। प्रश्न में दिया गया उत्तर प्रारूप ठीक-ठीक अपनाएँ।\n2. लिखित उत्तर दबाएँ और गलत दावा दर्ज करें। प्रमाण-पथ केवल तभी जोड़ें जब प्रश्न माँगे।",
        "memory_select": "कैसे खेलें — ASTRAL PARADOX\nलक्ष्य: सत्यापित रिकॉर्ड से गलत सिद्ध होने वाले दावे को ढूँढ़ें।\n1. ड्रॉपडाउन से दावा चुनें। सबूत देखने के लिए समयरेखा या दावे की जाँच करें दबाएँ।\n2. दो दावों को पिन करें, फिर पिन किए गए दावों की तुलना करें दबाएँ। जोड़ी गलत हो तो एक दावा हटाकर दूसरा जाँचें।\n3. तुलना स्वीकार होने पर लिखित उत्तर दबाएँ और प्रश्न के प्रारूप में जवाब दें।",
        "fracture_minimum_cut": "कैसे खेलें — GEODE: FRACTURE\nलक्ष्य: स्रोत S से महत्वपूर्ण नोड T तक जाने वाले हर निर्देशित मार्ग को न्यूनतम कुल isolation cost में रोकें।\n1. निर्देशित लिंक और हर लिंक की अलगाव लागत पढ़ें। ऐसे लिंक चुनें जो S से T तक के सभी मार्ग रोक दें।\n2. लिखित निदान दबाएँ। चुने गए लिंक IDs को बढ़ते क्रम में लिखें और अंत में कुल लागत दें (उदाहरण: L2 L4 17)। प्रश्न न माँगे तो अतिरिक्त प्रमाण न लिखें।",
        "fracture_simple": "कैसे खेलें — GEODE: FRACTURE\nलक्ष्य: प्रश्न में दिया गया छोटा स्कैन हल करें। Initiate में LOAD की तुलना केवल एक reactor सीमा से करें; सीमा से अधिक लोड ही ओवरलोड है, बराबर होना सुरक्षित है।\n1. ओवरलोड लिंक ढूँढ़ने को कहा गया हो तो केवल उसका ID लिखें (जैसे LINK C)।\n2. चिह्नित लिंक की जाँच हो तो PROBE LINK देखें और SAFE या OVERLOADED लिखें।\n3. लिखित निदान दबाएँ और केवल वही उत्तर दें जो प्रश्न माँगता है।",
        "fracture_probe": "कैसे खेलें — GEODE: FRACTURE\n1. प्रश्न में दिया गया PROBE LINK पढ़ें।\n2. उस लिंक के LOAD को दिखाई गई सीमा से तुलना करें। सीमा से अधिक = OVERLOADED; बराबर या कम = SAFE।\n3. लिखित निदान दबाएँ और केवल SAFE या OVERLOADED लिखें।",
        "fracture_advanced_pc": "कैसे खेलें — GEODE: FRACTURE\nलक्ष्य: अकेले ओवरलोड लिंक को अलग करें, सभी सुरक्षित लिंक जोड़ें, गलत कोण वाले नोड को सीधा करें और निदान जमा करें।\n1. ड्रॉपडाउन से लिंक चुनें और उसका लोड व सीमाएँ देखने के लिए क्रिस्टल की जाँच करें दबाएँ।\n2. ओवरलोड लिंक चुनकर अलग करें दबाएँ। हर सुरक्षित लिंक चुनकर जोड़ें दबाएँ।\n3. गलत दिशा वाले नोड को चुनें और घुमाएँ दबाएँ, जब तक कोण लक्ष्य से मेल न खाए।\n4. स्थिर करें दबाएँ, फिर सिमुलेट करें दबाएँ। सफल होने पर लिखित निदान दबाएँ और प्रश्न का प्रारूप अपनाएँ।",
        "fracture_advanced_phone": "कैसे खेलें — GEODE: FRACTURE\nलक्ष्य: ओवरलोड लिंक अलग करें, सभी सुरक्षित लिंक जोड़ें, गलत कोण वाले नोड को ठीक करें और निदान जमा करें।\n1. ड्रॉपडाउन से लिंक चुनें और क्रिस्टल की जाँच करें दबाकर रीडिंग देखें।\n2. ओवरलोड लिंक चुनकर अलग करें दबाएँ। हर सुरक्षित लिंक चुनकर जोड़ें दबाएँ।\n3. गलत दिशा वाला नोड चुनें और लक्ष्य कोण मिलने तक घुमाएँ दबाएँ।\n4. सिमुलेट करें दबाएँ। Phone Mode में स्थिरीकरण जाँच इसी चरण में होती है। सफल होने पर लिखित निदान दबाएँ।",
        "cipher_easy": "कैसे खेलें — ASTRAL CIPHER\nलक्ष्य: सिफरटेक्स्ट से मूल वाक्यांश बिल्कुल सही वापस पाएँ।\n1. प्रश्न सिफर विधि और शिफ्ट या कुंजी दिखाता है। केवल उसी एक बदलाव को उलटें; दूसरी विधि का अनुमान न लगाएँ।\n2. रूपांतरण दबाएँ, फिर सत्यापित करें दबाएँ। चेकसम सफल हो तो जमा करें दबाएँ और सही डिकोड किया हुआ वाक्यांश लिखें।",
        "cipher_advanced_pc": "कैसे खेलें — ASTRAL CIPHER\nलक्ष्य: मूल वाक्यांश वापस पाएँ और चेकसम पास करें।\n1. की लैब दबाएँ और मिली हुई कुंजी (पूछे जाने पर rail count भी) दर्ज करें।\n2. रूपांतरण दबाएँ। आवृत्ति, पैटर्न और तुलना वैकल्पिक विश्लेषण साधन हैं।\n3. सत्यापित करें दबाएँ। पास होने पर जमा करें दबाएँ और पूरा डिकोड किया हुआ वाक्यांश लिखें।",
        "cipher_advanced_phone": "कैसे खेलें — ASTRAL CIPHER\nलक्ष्य: मूल वाक्यांश वापस पाएँ और चेकसम पास करें।\n1. की लैब दबाएँ और मिली हुई कुंजी (पूछे जाने पर rail count भी) दर्ज करें। Phone Mode में यह रूपांतरण भी करता है।\n2. यदि प्रश्न में कुंजी पहले से दी गई है, तो रूपांतरण दबाएँ।\n3. सत्यापित करें दबाएँ। पास होने पर जमा करें दबाएँ और सही वाक्यांश लिखें।",
        "raid_easy": "कैसे खेलें — ASTRAL RAID\nलक्ष्य: अपनी टीम को जीवित रखते हुए Warden को हराएँ।\n1. मौजूदा इरादा और प्रश्न में दी गई शुरुआती प्रतिक्रिया कुंजी पढ़ें। उस इरादे के सामने लिखा बटन चुनें।\n2. यदि कुंजी में आक्रमण लिखा है, तो पहले लक्ष्य दबाएँ और फिर आक्रमण। अन्यथा कुंजी में दिए बचाव, कौशल या बाधा बटन चुनें।\n3. चाल की पुष्टि दबाएँ और अगले इरादे के लिए दोहराएँ। समन्वय वैकल्पिक है; Initiate में दो सही वार जीत दिला सकते हैं।",
        "raid_advanced": "कैसे खेलें — ASTRAL RAID\nलक्ष्य: टीम का HP खत्म होने से पहले Warden को हराएँ।\n1. मौजूदा इरादा, रणनीति निर्देश और प्रतिक्रिया-बदलाव नियम पढ़ें। उसी के अनुसार बटन चुनें।\n2. GUARD के दौरान आक्रमण चुनें तो पहले लक्ष्य चुनें। कौशल ऊर्जा खर्च करता है; आवश्यक चरण के लिए ऊर्जा बचाएँ।\n3. बटन चुनने के बाद चाल की पुष्टि दबाएँ। तीनों चरण पूरे करें। Scout और Coordinate वैकल्पिक सहायता कार्रवाइयाँ हैं।",
    },
    "ko": {
        "memory_direct": "플레이 방법 — ASTRAL PARADOX\n목표: 검증된 인과 기록과 모순되는 유일한 주장을 찾으세요.\n1. 기록과 문제 지시를 읽고 문제에서 지정한 답안 형식을 그대로 따르세요.\n2. 서술형 답변을 누르고 틀린 주장을 입력하세요. 증명 경로는 문제에서 요구할 때만 추가하세요.",
        "memory_select": "플레이 방법 — ASTRAL PARADOX\n목표: 검증된 기록에 의해 반박되는 주장을 찾으세요.\n1. 드롭다운에서 주장을 선택하고 타임라인 또는 주장 확인으로 증거를 살펴보세요.\n2. 두 주장을 고정한 뒤 고정 항목 비교를 누르세요. 틀린 조합이면 하나를 고정 해제하고 다른 주장을 조사하세요.\n3. 비교가 승인되면 서술형 답변을 누르고 문제의 형식대로 입력하세요.",
        "fracture_minimum_cut": "플레이 방법 — GEODE: FRACTURE\n목표: 시작점 S에서 핵심 노드 T로 가는 모든 방향 경로를 최소 총 격리 비용으로 차단하세요.\n1. 방향 링크와 각 링크의 격리 비용을 읽으세요. S에서 T로 가는 모든 경로를 막는 링크 집합을 고르세요.\n2. 서술형 진단을 누르고 선택한 링크 ID를 오름차순으로 입력한 뒤 총비용을 입력하세요(예: L2 L4 17). 문제에서 요구하지 않으면 추가 증명은 쓰지 마세요.",
        "fracture_simple": "플레이 방법 — GEODE: FRACTURE\n목표: 문제에 나온 간단한 스캔에 답하세요. Initiate에서는 LOAD를 하나의 원자로 한도와 비교합니다. 한도를 초과해야 과부하이며, 한도와 같으면 안전합니다.\n1. 과부하 링크를 찾으라는 문제면 링크 ID만 입력하세요(예: LINK C).\n2. 지정 링크 확인 문제면 PROBE LINK를 읽고 SAFE 또는 OVERLOADED로 답하세요.\n3. 서술형 진단을 누르고 문제에서 요청한 내용만 입력하세요.",
        "fracture_probe": "플레이 방법 — GEODE: FRACTURE\n1. 문제에 표시된 PROBE LINK를 읽으세요.\n2. 해당 링크의 LOAD를 표시된 한도와 비교하세요. 한도 초과 = OVERLOADED, 같거나 낮음 = SAFE입니다.\n3. 서술형 진단을 누르고 SAFE 또는 OVERLOADED만 입력하세요.",
        "fracture_advanced_pc": "플레이 방법 — GEODE: FRACTURE\n목표: 유일한 과부하 링크를 격리하고 안전한 링크를 모두 연결한 뒤, 어긋난 노드를 정렬하고 진단을 제출하세요.\n1. 드롭다운에서 링크를 고르고 크리스털 조사로 부하와 한도를 확인하세요.\n2. 과부하 링크를 선택해 격리하세요. 안전한 링크를 하나씩 선택해 연결하세요.\n3. 어긋난 노드를 고르고 목표 각도와 일치할 때까지 회전하세요.\n4. 안정화를 누른 다음 시뮬레이션을 누르세요. 통과하면 서술형 진단을 누르고 문제 형식대로 답하세요.",
        "fracture_advanced_phone": "플레이 방법 — GEODE: FRACTURE\n목표: 과부하 링크를 격리하고 안전한 링크를 모두 연결한 뒤, 어긋난 노드를 정렬하고 진단을 제출하세요.\n1. 드롭다운에서 링크를 고르고 크리스털 조사로 수치를 확인하세요.\n2. 과부하 링크를 선택해 격리하고, 안전한 링크를 각각 선택해 연결하세요.\n3. 어긋난 노드를 선택하고 목표 각도에 맞을 때까지 회전하세요.\n4. 시뮬레이션을 누르세요. Phone Mode에서는 이 단계에서 안정성도 자동 확인합니다. 통과하면 서술형 진단을 누르세요.",
        "cipher_easy": "플레이 방법 — ASTRAL CIPHER\n목표: 암호문에서 원래 문구를 정확히 복원하세요.\n1. 문제에 암호 방식과 이동량 또는 키가 표시됩니다. 그 한 가지 변환만 역으로 적용하세요.\n2. 변환을 누른 다음 검증을 누르세요. 체크섬이 통과하면 제출을 누르고 복원한 문구를 정확히 입력하세요.",
        "cipher_advanced_pc": "플레이 방법 — ASTRAL CIPHER\n목표: 원래 문구를 복원하고 체크섬을 통과하세요.\n1. 키 랩을 누르고 찾은 키(요청되면 레일 수도)를 입력하세요.\n2. 변환을 누르세요. 빈도, 패턴, 비교는 선택 사항인 분석 도구입니다.\n3. 검증을 누르세요. 통과하면 제출을 누르고 복원된 문구를 정확히 입력하세요.",
        "cipher_advanced_phone": "플레이 방법 — ASTRAL CIPHER\n목표: 원래 문구를 복원하고 체크섬을 통과하세요.\n1. 키 랩을 누르고 찾은 키(요청되면 레일 수도)를 입력하세요. Phone Mode에서는 변환도 함께 실행됩니다.\n2. 문제에 키가 이미 표시되어 있다면 변환을 누르세요.\n3. 검증을 누르세요. 통과하면 제출을 누르고 복원된 문구를 정확히 입력하세요.",
        "raid_easy": "플레이 방법 — ASTRAL RAID\n목표: 파티를 생존시키면서 Warden을 처치하세요.\n1. 현재 의도와 문제의 초보자 대응표를 읽고 해당 의도에 지정된 행동을 고르세요.\n2. 대응표에 공격이 표시되면 먼저 대상 지정을 누른 다음 공격을 누르세요. 그 외에는 대응표에 따라 방어, 스킬 또는 방해를 선택하세요.\n3. 턴 확정을 누르고 다음 의도에도 반복하세요. 협동은 선택 사항이며 Initiate에서는 두 번의 정확한 타격으로 승리할 수 있습니다.",
        "raid_advanced": "플레이 방법 — ASTRAL RAID\n목표: 파티의 HP가 바닥나기 전에 Warden을 처치하세요.\n1. 현재 의도, 교리 지시 및 응답 교체 규칙을 읽고 일치하는 행동을 선택하세요.\n2. GUARD에서 공격하려면 먼저 대상 지정을 누르세요. 스킬은 에너지를 소모하므로 필요한 턴에 대비하세요.\n3. 행동을 고른 뒤 턴 확정을 누르세요. 세 턴을 모두 진행하세요. 정찰과 협동은 선택 사항입니다.",
    },
}

_ARCADE_HINT_LABELS = {
    "en": {"observation": "Observation", "reasoning": "Reasoning", "guidance": "Guidance"},
    "vi": {"observation": "Quan sát", "reasoning": "Lập luận", "guidance": "Gợi ý"},
    "ja": {"observation": "観察", "reasoning": "推理", "guidance": "ヒント"},
    "zh-CN": {"observation": "观察", "reasoning": "推理", "guidance": "提示"},
    "hi": {"observation": "अवलोकन", "reasoning": "तर्क", "guidance": "संकेत"},
    "ko": {"observation": "관찰", "reasoning": "추론", "guidance": "힌트"},
}

_ARCADE_BUTTON_LABELS = {
    "vi": {
        "Rules": "Luật chơi", "Connect": "Kết nối", "Attack": "Tấn công",
        "Skill": "Kỹ năng", "Interrupt": "Ngắt quãng", "Target": "Mục tiêu",
        "Signal Frequency": "Tần suất tín hiệu",
        "Repeating-Letter Map": "Bản đồ chữ cái lặp",
        "Warden Telegraph": "Thông báo hành động của Warden",
        "Next intent": "Ý định tiếp theo",
        "Causal Comparison": "So sánh nhân quả",
        "Link Diagnostic": "Chẩn đoán liên kết",
    },
    "ja": {
        "Rules": "ルール", "Connect": "接続", "Attack": "攻撃",
        "Skill": "スキル", "Interrupt": "中断", "Target": "ターゲット",
        "Signal Frequency": "信号頻度",
        "Repeating-Letter Map": "反復文字マップ",
        "Warden Telegraph": "ウォーデンの行動予告",
        "Next intent": "次の意図",
        "Causal Comparison": "因果関係の比較",
        "Link Diagnostic": "リンク診断",
    },
    "zh-CN": {
        "Rules": "玩法", "Connect": "连接", "Attack": "攻击",
        "Skill": "技能", "Interrupt": "打断", "Target": "目标",
        "Signal Frequency": "信号频率",
        "Repeating-Letter Map": "重复字母分布",
        "Warden Telegraph": "Warden 行动预告",
        "Next intent": "下一意图",
        "Causal Comparison": "因果比较",
        "Link Diagnostic": "链路诊断",
    },
    "hi": {
        "Rules": "नियम", "Connect": "जोड़ें", "Attack": "आक्रमण",
        "Skill": "कौशल", "Interrupt": "रोकें", "Target": "लक्ष्य",
        "Signal Frequency": "सिग्नल आवृत्ति",
        "Repeating-Letter Map": "दोहराए गए अक्षरों का नक्शा",
        "Warden Telegraph": "वार्डन की कार्रवाई का संकेत",
        "Next intent": "अगला इरादा",
        "Causal Comparison": "कारणात्मक तुलना",
        "Link Diagnostic": "लिंक निदान",
    },
    "ko": {
        "Rules": "규칙", "Connect": "연결", "Attack": "공격",
        "Skill": "스킬", "Interrupt": "방해", "Target": "대상 지정",
        "Signal Frequency": "신호 빈도",
        "Repeating-Letter Map": "반복 문자 패턴",
        "Warden Telegraph": "워든 행동 예고",
        "Next intent": "다음 의도",
        "Causal Comparison": "인과 비교",
        "Link Diagnostic": "링크 진단",
    },
}


def localize_arcade_text(language: str, value: object) -> str:
    """Apply Arcade's prompt dictionary and the shared UI phrase fallback."""
    from museum.i18n import normalize_language
    from museum.build_i18n import build_text

    locale = normalize_language(language)
    # build_text already applies Arcade prompt translations, protocol fragments,
    # and the shared phrase catalog. Do not apply the prompt dictionary twice.
    source = build_text(locale, value)
    if locale in _ARCADE_BUTTON_LABELS:
        for original, translated in _ARCADE_BUTTON_LABELS[locale].items():
            source = re.sub(
                rf"\b{re.escape(original)}\b",
                lambda _match, replacement=translated: replacement,
                source,
                flags=re.IGNORECASE,
            )
    return source


def arcade_button_label(language: str, value: str) -> str:
    """Return a localized label for controls whose names overlap game data."""
    from museum.i18n import normalize_language
    from museum.i18n import ui_text

    locale = normalize_language(language)
    return _ARCADE_BUTTON_LABELS.get(locale, {}).get(value, ui_text(locale, value))


def arcade_hint_label(language: str, tier: str) -> str:
    """Return a localized label for an observation/reasoning/guidance hint."""
    from museum.i18n import normalize_language

    locale = normalize_language(language)
    return _ARCADE_HINT_LABELS.get(locale, _ARCADE_HINT_LABELS["en"]).get(str(tier), str(tier).title())


def arcade_action_guide(
    language: str,
    game: str,
    metadata: dict | None = None,
    *,
    phone_mode: bool = False,
    compact: bool = False,
) -> str:
    """Explain the actual buttons and action order for the current Arcade game."""
    from museum.i18n import normalize_language

    locale = normalize_language(language)
    copy = _ARCADE_ACTION_GUIDES.get(locale, _ARCADE_ACTION_GUIDES["en"])
    details = metadata if isinstance(metadata, dict) else {}
    rank = int(details.get("tier_rank", 0) or 0)
    direct_paradox = details.get("reasoning_archetype") in {
        "causal_intervention", "origin_node_identification",
    }
    if game in {"memory", "paradox"}:
        key = "memory_direct" if direct_paradox else "memory_select"
    elif game in {"expedition", "fracture"}:
        if rank == 0:
            key = "fracture_probe" if details.get("task_form") == "single_link_check" else "fracture_simple"
        elif details.get("reasoning_archetype") == "minimum_cut":
            key = "fracture_minimum_cut"
        else:
            key = "fracture_advanced_phone" if phone_mode else "fracture_advanced_pc"
    elif game == "cipher":
        if rank == 0:
            key = "cipher_easy"
        else:
            key = "cipher_advanced_phone" if phone_mode else "cipher_advanced_pc"
    elif game == "raid":
        key = "raid_easy" if rank == 0 else "raid_advanced"
    else:
        key = "memory_select"
    guide = copy[key]
    if compact:
        # Keep only the objective and first actionable cue in the persistent
        # banner; the Rules button exposes the complete ordered walkthrough.
        lines = guide.splitlines()
        if len(lines) > 3:
            guide = "\n".join(lines[:3])
        return guide
    return guide


def normalize_localized_arcade_answer(language: str, value: object) -> str:
    """Convert localized first-line conclusions to the canonical validator form."""
    locale = str(language or "en")
    lines = str(value or "").splitlines()
    if not lines:
        return str(value or "")
    first = lines[0].strip()
    paradox_patterns = {
        "vi": r"^(E-\d+)\s+xảy ra trước\s+(E-\d+)[.!]?$",
        "ja": r"^(E-\d+)\s+は\s+(E-\d+)\s+より前に発生[。.]?$",
        "zh-CN": r"^(E-\d+)\s+发生在\s+(E-\d+)\s+之前[。.]?$",
        "hi": r"^(E-\d+),\s*(E-\d+)\s*से पहले घटित हुआ[।.]?$",
        "ko": r"^(E-\d+)(?:은|는)\s*(E-\d+)\s*보다 먼저 발생[.!]?$",
        "es": r"^(E-\d+)\s+ocurrió antes que\s+(E-\d+)[.!]?$",
        "fr": r"^(E-\d+)\s+s’est produit avant\s+(E-\d+)[.!]?$",
        "de": r"^(E-\d+)\s+trat vor\s+(E-\d+) auf[.!]?$",
    }
    fracture_patterns = {
        "vi": r"^LIÊN KẾT ([A-Z]) BỊ QUÁ TẢI[.!]?$",
        "ja": r"^リンク([A-Z])が過負荷[。.]?$",
        "zh-CN": r"^链路([A-Z])过载[。.]?$",
        "hi": r"^लिंक ([A-Z]) ओवरलोड है[।.]?$",
        "ko": r"^링크 ([A-Z]) 과부하[.!]?$",
    }
    match = re.fullmatch(paradox_patterns.get(locale, r"(?!)"), first, flags=re.IGNORECASE)
    if match:
        lines[0] = f"{match.group(1)} occurred before {match.group(2)}"
        return "\n".join(lines)
    match = re.fullmatch(fracture_patterns.get(locale, r"(?!)"), first, flags=re.IGNORECASE)
    if match:
        lines[0] = f"LINK {match.group(1)} IS OVERLOADED"
        return "\n".join(lines)

    # Cipher payloads are intentionally not translated: only the short,
    # locale-specific label may be removed before exact payload validation.
    cipher_prefixes = {
        "en": ("decoded message:", "decoded phrase:"),
        "vi": ("bản giải mã:", "cụm từ đã giải mã:"),
        "ja": ("復号文：", "復号した語句："),
        "zh-CN": ("解码内容：", "解码短语："),
        "hi": ("डिकोड किया गया संदेश:", "डिकोड किया गया वाक्यांश:"),
        "ko": ("해독된 메시지:", "복호화된 문구:"),
        "es": ("mensaje descifrado:", "frase descifrada:"),
        "fr": ("message déchiffré :", "expression déchiffrée :"),
        "de": ("entschlüsselte nachricht:", "entschlüsselter ausdruck:"),
    }
    folded_first = first.casefold()
    for prefix in cipher_prefixes.get(locale, ()):
        if folded_first.startswith(prefix.casefold()):
            lines[0] = first[len(prefix):].strip()
            return "\n".join(lines)

    # Raid's outcome is invariant across locales; accept natural localized
    # conclusions while keeping one canonical, deterministic game result.
    raid_answers = {
        "en": ("TACTICAL VICTORY", "THE PARTY SURVIVES AND THE WARDEN FALLS", "THE WARDEN FALLS WHILE THE PARTY SURVIVES"),
        "vi": ("CHIẾN THẮNG TOÀN ĐỘI", "ĐỘI SỐNG SÓT VÀ WARDEN BỊ ĐÁNH BẠI", "WARDEN GỤC NGÃ, CẢ ĐỘI VẪN SỐNG SÓT"),
        "ja": ("部隊は生存し、ウォーデンを撃破", "全員が生き残り、ウォーデンを倒した"),
        "zh-CN": ("队伍存活并击败守卫者", "全队幸存，守卫者被击败"),
        "hi": ("दल सुरक्षित रहा और वार्डन हार गया", "पूरी टीम बची और वार्डन पराजित हुआ"),
        "ko": ("파티가 생존하고 워든을 격파했다", "팀 전원이 살아남고 워든을 물리쳤다"),
        "es": ("EL GRUPO SOBREVIVE Y EL GUARDIÁN CAE", "EL EQUIPO SOBREVIVE Y DERROTA AL GUARDIÁN"),
        "fr": ("LE GROUPE SURVIT ET LE GARDIEN TOMBE", "L'ÉQUIPE SURVIT ET VAINC LE GARDIEN"),
        "de": ("DIE GRUPPE ÜBERLEBT UND DER WÄCHTER FÄLLT", "DAS TEAM ÜBERLEBT UND BESIEGT DEN WÄCHTER"),
    }
    if first.casefold() in {item.casefold() for item in raid_answers.get(locale, ())}:
        lines[0] = "TACTICAL VICTORY"
        return "\n".join(lines)
    return str(value or "")


# The question-type guide is shared by the live Rules button and the banner
# status line. Labels and instructions are localized as a complete pair so
# players never see an untranslated type name beside translated instructions.
_QUESTION_TYPE_COPY = {
    "en": {
        "title": "QUESTION TYPES · HOW TO PLAY",
        "type": "Type",
        "how": "How to play",
        "current": "Current encounter",
        "open_ended": ("Open-ended", "Enter the answer manually; add evidence only when the prompt asks for it."),
        "logical_reasoning": ("Logical reasoning", "Combine multiple clues and follow each valid implication to reach the conclusion."),
        "scenario_analysis": ("Scenario analysis", "Evaluate the situation, choose a viable response and justify it with the given facts."),
        "mathematics": ("Mathematics", "Show the calculation or pattern that connects the supplied values to the result."),
        "cryptography": ("Cryptography", "Identify the cipher layers, derive the key and reverse each transformation in order."),
        "investigation": ("Investigation", "Inspect the case-file evidence and identify the claim that verified records contradict."),
        "strategy": ("Strategy", "Plan the full sequence of turns, balancing actions, timing and limited resources."),
        "constraint_challenge": ("Constraint challenge", "Find a valid solution while respecting every stated limit, step count and resource budget."),
    },
    "vi": {
        "title": "CÁC DẠNG CÂU HỎI · CÁCH CHƠI",
        "type": "Dạng",
        "how": "Cách chơi",
        "current": "Dạng trong màn hiện tại",
        "open_ended": ("Tự luận", "Tự nhập đáp án; chỉ thêm dẫn chứng khi đề yêu cầu."),
        "logical_reasoning": ("Suy luận logic", "Kết hợp nhiều manh mối và lần theo từng hệ quả hợp lệ để tìm kết luận."),
        "scenario_analysis": ("Phân tích tình huống", "Đánh giá tình huống, chọn phương án khả thi và giải thích dựa trên dữ kiện."),
        "mathematics": ("Toán học", "Trình bày phép tính nhiều bước hoặc quy luật nối các số liệu với kết quả."),
        "cryptography": ("Mật mã học", "Xác định các lớp mã, tự tìm khóa và đảo ngược từng phép biến đổi theo đúng thứ tự."),
        "investigation": ("Điều tra", "Đối chiếu hồ sơ và phát hiện mệnh đề mâu thuẫn với chứng cứ đã xác minh."),
        "strategy": ("Chiến lược", "Lập kế hoạch cho toàn bộ lượt chơi, cân bằng hành động, thời điểm và tài nguyên giới hạn."),
        "constraint_challenge": ("Thử thách ràng buộc", "Tìm lời giải hợp lệ trong mọi giới hạn, số bước và ngân sách tài nguyên."),
    },
    "ja": {
        "title": "問題形式・プレイ方法",
        "type": "形式",
        "how": "解き方",
        "current": "この遭遇の形式",
        "open_ended": ("自由記述", "答えを入力し、証拠は問題で求められた場合のみ追加してください。"),
        "logical_reasoning": ("論理的推論", "複数の手掛かりを組み合わせ、成立する推論をたどって結論を導きます。"),
        "scenario_analysis": ("シナリオ分析", "状況を評価し、実行可能な対応策を選び、与えられた事実で根拠を説明します。"),
        "mathematics": ("数学", "提示された数値を結ぶ多段階の計算やパターンを示します。"),
        "cryptography": ("暗号解読", "暗号の層を見分け、鍵を導き、各変換を正しい順序で逆にたどります。"),
        "investigation": ("調査", "事件ファイルの証拠を調べ、検証済み記録と矛盾する主張を特定します。"),
        "strategy": ("戦略", "行動、タイミング、限られた資源を調整し、複数ターンの計画を立てます。"),
        "constraint_challenge": ("制約チャレンジ", "すべての上限、手数、資源予算を守りながら有効な解を見つけます。"),
    },
    "zh-CN": {
        "title": "题目类型 · 玩法说明",
        "type": "类型",
        "how": "解题方式",
        "current": "当前关卡类型",
        "open_ended": ("开放作答", "输入答案；仅在题目要求时提供证据。"),
        "logical_reasoning": ("逻辑推理", "结合多条线索，沿着有效推论逐步得出结论。"),
        "scenario_analysis": ("情境分析", "评估当前情境，提出可行方案，并用已给事实说明理由。"),
        "mathematics": ("数学", "展示多步计算，或说明连接已知数值与结果的规律。"),
        "cryptography": ("密码学", "识别多层密码，自行推导密钥，并按顺序逆向还原每次变换。"),
        "investigation": ("调查取证", "检查案卷证据，找出与已核实记录相矛盾的说法。"),
        "strategy": ("策略规划", "规划多个回合的行动，平衡行动选择、时机和有限资源。"),
        "constraint_challenge": ("约束挑战", "在所有限制、步数和资源预算内找到可行解。"),
    },
    "hi": {
        "title": "प्रश्न के प्रकार · खेलने का तरीका",
        "type": "प्रकार",
        "how": "कैसे हल करें",
        "current": "मौजूदा चुनौती का प्रकार",
        "open_ended": ("खुला उत्तर", "उत्तर स्वयं लिखें; प्रमाण केवल तभी दें जब प्रश्न माँगे।"),
        "logical_reasoning": ("तार्किक तर्क", "कई संकेतों को जोड़ें और वैध निष्कर्षों का अनुसरण करके उत्तर तक पहुँचें।"),
        "scenario_analysis": ("परिस्थिति विश्लेषण", "स्थिति का मूल्यांकन करें, व्यवहार्य उपाय सुझाएँ और दिए गए तथ्यों से कारण समझाएँ।"),
        "mathematics": ("गणित", "दिए गए मानों से परिणाम तक पहुँचाने वाली बहु-चरणीय गणना या पैटर्न दिखाएँ।"),
        "cryptography": ("कूटलेखन", "सिफर की परतें पहचानें, कुंजी स्वयं निकालें और हर रूपांतरण को सही क्रम में उलटें।"),
        "investigation": ("जाँच", "केस फ़ाइल के साक्ष्य देखें और सत्यापित रिकॉर्ड से टकराने वाले दावे को पहचानें।"),
        "strategy": ("रणनीति", "कई चरणों की योजना बनाएँ और कार्रवाइयों, समय तथा सीमित संसाधनों का संतुलन रखें।"),
        "constraint_challenge": ("सीमा चुनौती", "सभी निर्धारित सीमाओं, चरणों और संसाधन बजट का पालन करते हुए हल निकालें।"),
    },
    "ko": {
        "title": "문제 유형 · 풀이 방법",
        "type": "유형",
        "how": "풀이 방법",
        "current": "현재 조우 유형",
        "open_ended": ("서술형", "답을 직접 입력하고 근거는 문제에서 요청한 경우에만 추가하세요。"),
        "logical_reasoning": ("논리 추론", "여러 단서를 결합하고 유효한 추론을 따라 결론을 도출하세요."),
        "scenario_analysis": ("상황 분석", "상황을 평가하고 실행 가능한 해결책을 제안한 뒤 주어진 사실로 근거를 설명하세요."),
        "mathematics": ("수학", "주어진 수치와 결과를 연결하는 다단계 계산이나 패턴을 제시하세요."),
        "cryptography": ("암호학", "암호 계층을 식별하고 키를 직접 찾아 각 변환을 올바른 순서로 역산하세요."),
        "investigation": ("조사", "사건 기록의 증거를 살펴 검증된 기록과 모순되는 주장을 찾으세요."),
        "strategy": ("전략", "여러 턴에 걸친 계획을 세우고 행동, 타이밍, 제한된 자원을 조율하세요."),
        "constraint_challenge": ("제약 도전", "정해진 모든 제한, 단계 수, 자원 예산을 지키면서 유효한 해답을 찾으세요."),
    },
}

# The language selector exposes nine locales. Keep the question taxonomy complete
# in Spanish, French and German as well as the five original Arcade locales.
_QUESTION_TYPE_COPY.update({
    "es": {
        "title": "TIPOS DE PREGUNTAS · CÓMO JUGAR", "type": "Tipo", "how": "Cómo resolver", "current": "Desafío actual",
        "open_ended": ("Respuesta abierta", "Introduce la respuesta; añade pruebas solo si se solicitan."),
        "logical_reasoning": ("Razonamiento lógico", "Combina pistas y sigue las implicaciones válidas."),
        "scenario_analysis": ("Análisis de escenarios", "Evalúa la situación y elige una respuesta viable según los datos."),
        "mathematics": ("Matemáticas", "Calcula o identifica el patrón que conecta los valores con el resultado."),
        "cryptography": ("Criptografía", "Identifica las capas del cifrado y revierte cada transformación en orden."),
        "investigation": ("Investigación", "Contrasta las pruebas e identifica la afirmación incompatible con los registros."),
        "strategy": ("Estrategia", "Planifica los turnos equilibrando acciones, tiempos y recursos."),
        "constraint_challenge": ("Desafío de restricciones", "Encuentra una solución que respete todos los límites y recursos."),
    },
    "fr": {
        "title": "TYPES DE QUESTIONS · COMMENT JOUER", "type": "Type", "how": "Méthode", "current": "Défi actuel",
        "open_ended": ("Réponse libre", "Saisissez la réponse ; ajoutez des preuves uniquement si elles sont demandées."),
        "logical_reasoning": ("Raisonnement logique", "Combinez les indices et suivez les implications valides."),
        "scenario_analysis": ("Analyse de situation", "Évaluez la situation et choisissez une réponse viable selon les faits."),
        "mathematics": ("Mathématiques", "Effectuez le calcul ou trouvez le motif reliant les valeurs au résultat."),
        "cryptography": ("Cryptographie", "Identifiez les couches du chiffrement et inversez chaque transformation dans l’ordre."),
        "investigation": ("Enquête", "Comparez les preuves et trouvez l’affirmation contredite par les archives."),
        "strategy": ("Stratégie", "Planifiez les tours en équilibrant actions, timing et ressources."),
        "constraint_challenge": ("Défi sous contraintes", "Trouvez une solution respectant toutes les limites et ressources."),
    },
    "de": {
        "title": "FRAGETYPEN · SPIELANLEITUNG", "type": "Typ", "how": "Vorgehen", "current": "Aktuelle Herausforderung",
        "open_ended": ("Freie Antwort", "Gib die Antwort ein; Belege nur, wenn sie ausdrücklich verlangt werden."),
        "logical_reasoning": ("Logisches Denken", "Kombiniere Hinweise und folge gültigen Schlussfolgerungen."),
        "scenario_analysis": ("Situationsanalyse", "Bewerte die Lage und wähle anhand der Fakten eine umsetzbare Reaktion."),
        "mathematics": ("Mathematik", "Berechne das Ergebnis oder erkenne das Muster zwischen den Werten."),
        "cryptography": ("Kryptografie", "Erkenne die Verschlüsselungsebenen und kehre jede Umwandlung in der richtigen Reihenfolge um."),
        "investigation": ("Ermittlung", "Prüfe die Belege und finde die Aussage, die den Aufzeichnungen widerspricht."),
        "strategy": ("Strategie", "Plane alle Runden und stimme Aktionen, Timing und begrenzte Ressourcen ab."),
        "constraint_challenge": ("Nebenbedingungen", "Finde eine Lösung, die alle Grenzwerte und Ressourcen einhält."),
    },
})



def _question_type_locale(language: str) -> dict:
    locale = str(language or "en")
    return _QUESTION_TYPE_COPY.get(locale, _QUESTION_TYPE_COPY["en"])


def question_type_summary(language: str, metadata: dict) -> str:
    """Return the current encounter's localized type and primary solving cue."""
    copy = _question_type_locale(language)
    tags = metadata.get("question_type_tags", ())
    primary = metadata.get("question_type", "logical_reasoning")
    if primary not in QUESTION_TYPE_IDS:
        primary = "logical_reasoning"
    if not isinstance(tags, (list, tuple)):
        tags = (primary,)
    tags = [tag for tag in tags if tag in QUESTION_TYPE_IDS]
    if primary not in tags:
        tags.insert(0, primary)
    primary_label, primary_how = copy.get(primary, _QUESTION_TYPE_COPY["en"][primary])
    supporting = [
        copy.get(tag, _QUESTION_TYPE_COPY["en"][tag])[0]
        for tag in tags if tag != primary
    ]
    label = primary_label + ((" · " + " / ".join(supporting)) if supporting else "")
    return (
        f"{copy['type']}: {label}\n"
        f"{copy['how']}: {primary_how}"
    )


def question_type_guide(language: str, metadata: dict | None = None) -> str:
    """Render the eight-type guide shown by the in-game Rules control."""
    copy = _question_type_locale(language)
    lines = [copy["title"], f"{copy['type']} | {copy['how']}"]
    for key in QUESTION_TYPE_IDS:
        label, how = copy[key]
        lines.append(f"{label} — {how}")
    if isinstance(metadata, dict):
        active = metadata.get("question_type_tags", ())
        if isinstance(active, (list, tuple)):
            labels = [
                copy.get(tag, _QUESTION_TYPE_COPY["en"].get(tag, (tag, "")))[0]
                for tag in active if tag in QUESTION_TYPE_IDS
            ]
            if labels:
                lines.extend(("", f"{copy['current']}: " + " · ".join(labels)))
    return "\n".join(lines)


QUESTION_TYPE_IDS = (
    "open_ended", "logical_reasoning", "scenario_analysis", "mathematics",
    "cryptography", "investigation", "strategy", "constraint_challenge",
)


_ACTIVE_LINK_TELEMETRY_COPY = {
    "vi": "SỐ LIỆU TỪNG LIÊN KẾT (dùng các chỉ số này để chẩn đoán):",
    "ja": "各リンクの計測値（すべての診断にこの数値を使用）：",
    "zh-CN": "各链路遥测数据（请使用这些读数进行判断）：",
    "hi": "हर लिंक का टेलीमेट्री डेटा (निष्कर्ष के लिए इन्हीं मानों का उपयोग करें):",
    "ko": "링크별 계측 데이터(진단 시 아래 수치를 사용하세요):",
}
_ACTIVE_LINK_TELEMETRY_SOURCE = "ACTIVE LINK TELEMETRY (use these readings for every diagnosis):"
for _locale, _translation in _ACTIVE_LINK_TELEMETRY_COPY.items():
    _PROMPT_COPY[_locale][_ACTIVE_LINK_TELEMETRY_SOURCE] = _translation

