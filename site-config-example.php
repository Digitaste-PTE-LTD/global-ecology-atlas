<?php
// Settings for the chat on ecology.digitaste.ai. Opened from the web, this file shows an empty page. Never put it on GitHub once it holds a key.
// Put the Claude API key between the quotes after 'key' and save. Without a key the page shows no chat.
return [
  'key' => '',
  'model' => 'claude-sonnet-5-6',
  'daily_usd' => 5,           // the chat stops for the day once this much is spent (UTC day)
  'per_visitor_hour' => 60,   // rounds per visitor and hour; one question takes about 2 to 4 rounds
];
