from typing import ClassVar

from rubicon.objc import (
    SEL,
    ObjCBlock,
    ObjCInstance,
    objc_method,
    objc_property,
)
from travertino.size import at_least

from toga_iOS.colors import native_color
from toga_iOS.libs import (
    NSIndexPath,
    UIColor,
    UIContextualAction,
    UIContextualActionStyle,
    UIControlEventValueChanged,
    UIRefreshControl,
    UISwipeActionsConfiguration,
    UITableViewCell,
    UITableViewCellAccessoryDisclosureIndicator,
    UITableViewCellAccessoryNone,
    UITableViewCellSeparatorStyleNone,
    UITableViewCellStyleSubtitle,
    UITableViewController,
    UITableViewScrollPositionNone,
)
from toga_iOS.widgets.base import Widget


class TogaTableViewController(UITableViewController):
    interface = objc_property(object, weak=True)
    impl = objc_property(object, weak=True)

    @objc_method
    def numberOfSectionsInTableView_(self) -> int:
        return 1

    @objc_method
    def tableView_numberOfRowsInSection_(self, tableView, section: int) -> int:
        return len(self.interface.data) if self.interface.data else 0

    @objc_method
    def tableView_cellForRowAtIndexPath_(self, tableView, indexPath):
        cell = tableView.dequeueReusableCellWithIdentifier("row")
        if cell is None:
            cell = UITableViewCell.alloc().initWithStyle(
                UITableViewCellStyleSubtitle, reuseIdentifier="row"
            )

        value = self.interface.data[indexPath.item]

        try:
            label = getattr(value, self.interface.accessors[0])
            if label is None:
                cell.textLabel.text = self.interface.missing_value
            else:
                cell.textLabel.text = str(label)
        except AttributeError:
            cell.textLabel.text = self.interface.missing_value

        try:
            label = getattr(value, self.interface.accessors[1])
            if label is None:
                cell.detailTextLabel.text = self.interface.missing_value
            else:
                cell.detailTextLabel.text = str(label)
        except AttributeError:
            cell.detailTextLabel.text = self.interface.missing_value

        try:
            cell.imageView.image = getattr(
                value, self.interface.accessors[2]
            )._impl.native
        except AttributeError:
            cell.imageView.image = None

        if self.impl._color is None:
            cell.textLabel.textColor = self.impl._default_title_color
            cell.detailTextLabel.textColor = self.impl._default_subtitle_color
        else:
            cell.textLabel.textColor = self.impl._color
            cell.detailTextLabel.textColor = self.impl._color
        cell.backgroundColor = UIColor.clearColor

        # When the list is the context of a DetailContainer, selecting a row shows
        # more detail; an arrow on each row indicates this.
        cell.accessoryType = (
            UITableViewCellAccessoryDisclosureIndicator
            if self.impl.detail_indicator
            else UITableViewCellAccessoryNone
        )
        return cell

    @objc_method
    def tableView_didSelectRowAtIndexPath_(self, tableView, indexPath):
        self.interface.on_select()

    # UITableViewDelegate methods
    @objc_method
    def tableView_trailingSwipeActionsConfigurationForRowAtIndexPath_(
        self, tableView, indexPath
    ):
        if self.impl.primary_action_enabled:
            actions = [
                UIContextualAction.contextualActionWithStyle(
                    (
                        UIContextualActionStyle.Destructive
                        if self.interface._primary_action in self.impl.DESTRUCTIVE_NAMES
                        else UIContextualActionStyle.Normal
                    ),
                    title=self.interface._primary_action,
                    handler=self.impl.primary_action_handler(indexPath.row),
                )
            ]
        else:
            actions = []

        return UISwipeActionsConfiguration.configurationWithActions(actions)

    @objc_method
    def tableView_leadingSwipeActionsConfigurationForRowAtIndexPath_(
        self, tableView, indexPath
    ):
        if self.impl.secondary_action_enabled:
            actions = [
                UIContextualAction.contextualActionWithStyle(
                    (
                        UIContextualActionStyle.Destructive
                        if self.interface._secondary_action
                        in self.impl.DESTRUCTIVE_NAMES
                        else UIContextualActionStyle.Normal
                    ),
                    title=self.interface._secondary_action,
                    handler=self.impl.secondary_action_handler(indexPath.row),
                )
            ]
        else:
            actions = []

        return UISwipeActionsConfiguration.configurationWithActions(actions)

    @objc_method
    def refresh(self):
        self.interface.on_refresh()


class DetailedList(Widget):
    DESTRUCTIVE_NAMES: ClassVar[set[str]] = {"Delete", "Remove"}

    def create(self):
        self.native_controller = TogaTableViewController.alloc().init()
        self.native_controller.interface = self.interface
        self.native_controller.impl = self

        self.native = self.native_controller.tableView
        self.native.separatorStyle = UITableViewCellSeparatorStyleNone
        self.native.delegate = self.native_controller

        self.primary_action_enabled = False
        self.secondary_action_enabled = False
        self.detail_indicator = False
        self._color = None
        default_cell = UITableViewCell.alloc().initWithStyle(
            UITableViewCellStyleSubtitle, reuseIdentifier=None
        )
        self._default_title_color = default_cell.textLabel.textColor
        self._default_subtitle_color = default_cell.detailTextLabel.textColor

        # Add the layout constraints
        self.add_constraints()

    def set_refresh_enabled(self, enabled):
        if enabled:
            if self.native_controller.refreshControl is None:
                self.native_controller.refreshControl = UIRefreshControl.alloc().init()
                self.native_controller.refreshControl.addTarget(
                    self.native_controller,
                    action=SEL("refresh"),
                    forControlEvents=UIControlEventValueChanged,
                )
        else:
            if self.native_controller.refreshControl:
                self.native_controller.refreshControl.removeFromSuperview()
            self.native_controller.refreshControl = None

    def set_color(self, color):
        self._color = native_color(color)
        self.native.reloadData()

    def set_primary_action_enabled(self, enabled):
        self.primary_action_enabled = enabled

    def primary_action_handler(self, row):
        def handle_primary_action(
            action: ObjCInstance,
            sourceView: ObjCInstance,
            actionPerformed: ObjCInstance,
        ) -> None:
            item = self.interface.data[row]
            self.interface.on_primary_action(row=item)
            ObjCBlock(actionPerformed, None, bool)(True)

        return handle_primary_action

    def set_secondary_action_enabled(self, enabled):
        self.secondary_action_enabled = enabled

    def secondary_action_handler(self, row):
        def handle_secondary_action(
            action: ObjCInstance,
            sourceView: ObjCInstance,
            actionPerformed: ObjCInstance,
        ) -> None:
            item = self.interface.data[row]
            self.interface.on_secondary_action(row=item)
            ObjCBlock(actionPerformed, None, bool)(True)

        return handle_secondary_action

    def after_on_refresh(self, widget, result):
        self.native_controller.refreshControl.endRefreshing()
        self.native_controller.tableView.reloadData()

    def change_source(self, source):
        self.native.reloadData()

    # Alias for backwards compatibility:
    # March 2026: In 0.5.3 and earlier, notification methods
    # didn't start with 'source_'
    def insert(self, index, item):
        import warnings

        warnings.warn(
            "The insert() method is deprecated. Use source_insert() instead.",
            DeprecationWarning,
            stacklevel=1,
        )
        self.source_insert(index=index, item=item)

    def source_insert(self, *, index, item):
        self.native.reloadData()

    # Alias for backwards compatibility:
    # March 2026: In 0.5.3 and earlier, notification methods
    # didn't start with 'source_'
    def change(self, item):
        import warnings

        warnings.warn(
            "The change() method is deprecated. Use source_change() instead.",
            DeprecationWarning,
            stacklevel=1,
        )
        self.source_change(item=item)

    def source_change(self, *, item):
        self.native.reloadData()

    # Alias for backwards compatibility:
    # March 2026: In 0.5.3 and earlier, notification methods
    # didn't start with 'source_'
    def remove(self, item, index):
        import warnings

        warnings.warn(
            "The remove() method is deprecated. Use source_remove() instead.",
            DeprecationWarning,
            stacklevel=1,
        )
        self.source_remove(index=index, item=item)

    def source_remove(self, *, index, item):
        self.native.reloadData()

    # Alias for backwards compatibility:
    # March 2026: In 0.5.3 and earlier, notification methods
    # didn't start with 'source_'
    def clear(self):
        import warnings

        warnings.warn(
            "The clear() method is deprecated. Use source_clear() instead.",
            DeprecationWarning,
            stacklevel=1,
        )
        self.source_clear()

    def source_clear(self):
        self.native.reloadData()

    def set_detail_indicator(self, enabled):
        # Used by DetailContainer to mark rows that lead to more detail.
        self.detail_indicator = enabled
        self.native.reloadData()

    def clear_selection(self):
        # Used by DetailContainer when the user returns from the detail view.
        # Deselecting (rather than reloading the data) preserves the scroll position.
        for path in self.native.indexPathsForSelectedRows or []:
            self.native.deselectRowAtIndexPath(path, animated=True)

    def get_selection(self):
        path = self.native.indexPathForSelectedRow
        if path:
            return path.item
        else:
            return None

    def scroll_to_row(self, row):
        self.native.scrollToRowAtIndexPath(
            NSIndexPath.indexPathForRow(row, inSection=0),
            atScrollPosition=UITableViewScrollPositionNone,
            animated=False,
        )

    def rehint(self):
        self.interface.intrinsic.width = at_least(self.interface._MIN_WIDTH)
        self.interface.intrinsic.height = at_least(self.interface._MIN_HEIGHT)
