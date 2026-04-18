import os


class CommandReleaseConfig:
    def __init__(self, test_guild_ids: list[int], global_commands: set[str]):
        self.test_guild_ids = test_guild_ids
        self.global_commands = global_commands

    @classmethod
    def from_env(cls) -> "CommandReleaseConfig":
        test_guild_ids_raw = os.getenv("TEST_GUILD_IDS", "")
        global_commands_raw = os.getenv("GLOBAL_COMMANDS", "")

        test_guild_ids = []
        for guild_id in test_guild_ids_raw.split(","):
            stripped = guild_id.strip()
            if not stripped:
                continue
            if stripped.isdigit():
                test_guild_ids.append(int(stripped))

        global_commands = {
            command_name.strip()
            for command_name in global_commands_raw.split(",")
            if command_name.strip()
        }
        return cls(test_guild_ids=test_guild_ids, global_commands=global_commands)

    def is_global(self, command_name: str, default_global: bool = False) -> bool:
        if command_name in self.global_commands:
            return True
        return default_global
