import asyncio

import toga
from toga.constants import COLUMN
from toga.style import Pack


class TogaDemo(toga.App):
    def startup(self):
        # Create the main window
        self.main_window = toga.MainWindow()

        left_table = toga.Table(
            columns=["Hello", "World"],
            data=[
                ("root1", "value1"),
                ("root2", "value2"),
                ("root3", "value3"),
                ("root4", "value4"),
            ],
        )

        try:
            left_tree = toga.Tree(
                columns=["Navigate"],
                data={
                    ("root1",): {},
                    ("root2",): {
                        ("root2.1",): None,
                        ("root2.2",): {
                            ("root2.2.1",): None,
                            ("root2.2.2",): None,
                            ("root2.2.3",): None,
                        },
                    },
                },
            )
        except NotImplementedError:
            # For now, Winforms doesn't implement tree.
            left_tree = toga.Box()

        left_container = toga.OptionContainer(
            content=[
                ("Table", left_table),
                ("Tree", left_tree),
            ]
        )

        right_content = toga.Box(style=Pack(direction=COLUMN))
        for b in range(10):
            right_content.add(
                toga.Button(
                    f"Hello world {b}",
                    on_press=self.button_handler,
                    style=Pack(margin=20),
                )
            )

        right_container = toga.ScrollContainer()

        right_container.content = right_content

        split = toga.SplitContainer()

        split.content = [left_container, right_container]

        cmd1 = toga.Command(
            self.action1,
            "Action 1",
            tooltip="Perform action 1",
            icon="resources/brutus",
        )
        cmd2 = toga.Command(
            self.action2,
            "Action 2",
            tooltip="Perform action 2",
            icon=toga.Icon.DEFAULT_ICON,
        )

        self.main_window.toolbar.add(cmd1, cmd2)

        self.main_window.content = split

        # Show the main window
        self.main_window.show()

    async def button_handler(self, widget):
        print("button press")
        for i in range(10):
            await asyncio.sleep(1)
            print(f"still running... (iteration {i})")

    async def action1(self, widget):
        await self.main_window.dialog(toga.InfoDialog("Toga", "THIS! IS! TOGA!!"))

    async def action2(self, widget):
        if await self.main_window.dialog(
            toga.QuestionDialog("Toga", "Is this cool or what?")
        ):
            await self.main_window.dialog(
                toga.InfoDialog("Happiness", "I know, right! :-)")
            )
        else:
            await self.main_window.dialog(
                toga.InfoDialog("Shucks...", "Well aren't you a spoilsport... :-(")
            )


def main():
    return TogaDemo("Toga Demo", "org.beeware.toga-demo")
