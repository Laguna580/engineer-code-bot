import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError

import main


class GroupMessageTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        patcher = patch.object(main, "STATE_FILE", Path(self.dir.name, "message_id"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.bot = MagicMock(
            send_message=AsyncMock(return_value=MagicMock(message_id=77)),
            edit_message_text=AsyncMock(),
            pin_chat_message=AsyncMock(),
        )

    async def test_edits_existing(self):
        await main.GroupMessage().update(self.bot)
        self.bot.edit_message_text.assert_awaited_once()
        self.bot.send_message.assert_not_awaited()

    async def test_recreates_deleted_and_remembers(self):
        self.bot.edit_message_text.side_effect = TelegramBadRequest(
            MagicMock(), "Bad Request: message to edit not found"
        )
        await main.GroupMessage().update(self.bot)
        self.bot.send_message.assert_awaited_once()
        self.assertEqual(main.GroupMessage().message_id, 77)

    async def test_network_error_does_not_create_duplicate(self):
        self.bot.edit_message_text.side_effect = TelegramNetworkError(MagicMock(), "timeout")
        with self.assertRaises(TelegramNetworkError):
            await main.GroupMessage().update(self.bot)
        self.bot.send_message.assert_not_awaited()

    def test_fits_telegram_limit(self):
        self.assertLess(len(main.full_text(datetime(2026, 12, 22, tzinfo=timezone.utc))), 4096)


if __name__ == "__main__":
    unittest.main()
