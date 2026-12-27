<?php return [
  'key' => '',


  // 把 DeepSeek 或 Claude 的密钥贴在上面那对单引号中间，然后保存。没有密钥时，网页不显示 AI 对话。
  // Paste a DeepSeek or Claude API key between the quotes above and save. Without a key the page shows no chat.
  // Opened from the web, this file shows an empty page. Never put it on GitHub once it holds a key.
  'model' => '',              // empty: deepseek-flash or claude-sonnet-5-6, by the key
  'daily_usd' => 5,           // the chat stops for the day once this much is spent (UTC day)
  'per_visitor_hour' => 60,   // rounds per visitor and hour; one question takes about 2 to 4 rounds
];
