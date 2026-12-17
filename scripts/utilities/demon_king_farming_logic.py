import sys
import threading
import time
from enum import Enum, auto

import numpy as np
import pyautogui as pyautogui
import utilities.vision_images as vio
from utilities.card_data import CardColors
from utilities.dk_fighter import DemonKingFighter
from utilities.dk_hard_fighting_strategies import DemonKingHardBattleStrategy
from utilities.general_farmer_interface import CHECK_IN_HOUR, IFarmer
from utilities.general_farmer_interface import States as GlobalStates
from utilities.general_fighter_interface import IBattleStrategy, IFighter
from utilities.logging_utils import LoggerWrapper
from utilities.utilities import (
    capture_window,
    determine_unit_types,
    drag_im,
    find,
    find_and_click,
    find_rect,
    get_click_point_from_rectangle,
)

logger = LoggerWrapper(name="DemonKingLogger", log_to_file=False)


class States(Enum):
    GOING_TO_DK = auto()
    OPEN_DK = auto()
    PREPARE_FIGHT = auto()
    FIGHTING = auto()
    EXIT_FARMER = auto()


class DemonKingFarmer(IFarmer):

    num_fights = 0

    num_clears = 0

    dk_difficulty = "hard"

    unit_colors: list[CardColors] = []

    def __init__(
        self,
        starting_state=States.GOING_TO_DK,
        battle_strategy: IBattleStrategy = None,  # No need
        dk_difficulty: str = "hard",  # Demon King difficulty
        num_clears: str | float | int = 20,  # How many coins to use at most
        **kwargs,
    ):
        # To initialize the Daily Farmer thread
        super().__init__()

        self.current_state = starting_state

        DemonKingFarmer.dk_difficulty = dk_difficulty
        dk_strategy = self._resolve_dk_strategy()

        self.max_clears = float(num_clears)
        if self.max_clears < float("inf"):
            print(f"We'll do at most {int(self.max_clears)} runs")

        # Using composition to decouple the main farmer logic from the actual fight.
        # Pass in the callback to call after the fight is complete
        self.fighter: IFighter = DemonKingFighter(
            battle_strategy=dk_strategy,
            callback=self.fight_complete_callback,
            enable_phase2_team_switch=(DemonKingFarmer.dk_difficulty == "hell"),
        )
        self.dk_fighting_thread: threading.Thread = None

    def _resolve_dk_strategy(self) -> type[IBattleStrategy]:
        """Resolve the configured Demon King strategy, falling back to hard when unavailable."""
        if DemonKingFarmer.dk_difficulty == "hard":
            return DemonKingHardBattleStrategy

        if DemonKingFarmer.dk_difficulty == "hell":
            try:
                from utilities.dk_hell_fighting_strategies import (
                    DemonKingHellBattleStrategy,
                )

                return DemonKingHellBattleStrategy
            except Exception as exc:
                return self._fallback_to_hard_difficulty("Hell", exc)

        raise RuntimeError(f"Unknown Demon King difficulty: {DemonKingFarmer.dk_difficulty}")

    def _fallback_to_hard_difficulty(self, requested_difficulty: str, exc: Exception) -> type[IBattleStrategy]:
        """Use the hard strategy and hard in-game difficulty when a requested strategy is unavailable."""
        print(
            f"[WARN] {requested_difficulty} DK strategy unavailable ({exc}). "
            "Falling back to hard difficulty and hard strategy."
        )
        DemonKingFarmer.dk_difficulty = "hard"
        return DemonKingHardBattleStrategy

    def _click_difficulty(self, screenshot: np.ndarray, window_location: tuple):
        """Select or reveal the difficulty; return whether an action was taken."""
        if DemonKingFarmer.dk_difficulty == "hell":
            return find_and_click(vio.hell_difficulty, screenshot, window_location, sleep_time=0.3)
        elif DemonKingFarmer.dk_difficulty == "hard":
            if find_and_click(vio.hard_difficulty, screenshot, window_location, sleep_time=0.3):
                return True
            else:
                extreme_rect = find_rect(vio.extreme_difficulty, screenshot, threshold=0.6)
                hell_rect = find_rect(vio.hell_difficulty, screenshot, threshold=0.6)
                if extreme_rect is not None and hell_rect is not None:
                    drag_im(
                        get_click_point_from_rectangle(extreme_rect),
                        get_click_point_from_rectangle(hell_rect),
                        window_location,
                    )
                    time.sleep(0.5)
                    return True
        return False

    def going_to_dk_state(self):
        screenshot, window_location = capture_window()

        if find(vio.register_coins, screenshot):
            self.current_state = States.OPEN_DK
            print("Opening the Demon King fight.")
            return

        if find(vio.startbutton, screenshot):
            self.current_state = States.FIGHTING
            print("Starting the Demon King fight.")
            return

        for button, threshold in ((vio.battle_menu, 0.6), (vio.weekly, 0.7), (vio.demon_king, 0.8)):
            if find_and_click(button, screenshot, window_location, threshold=threshold, sleep_time=0.3):
                return

        if find_and_click(vio.apply, screenshot, window_location, sleep_time=0.3):
            return
        if self._click_difficulty(screenshot, window_location):
            return

        # Recover from result popups when no navigation action was available.
        find_and_click(vio.ok_main_button, screenshot, window_location, sleep_time=0.3)

    def open_dk_state(self):
        """Open the DK fight"""
        screenshot, window_location = capture_window()

        time.sleep(1.5)
        find_and_click(vio.x3, screenshot, window_location, threshold=0.8, sleep_time=1)
        find_and_click(vio.register_coins, screenshot, window_location, sleep_time=1)
        if find_and_click(vio.apply, screenshot, window_location):
            self.current_state = States.PREPARE_FIGHT
            print("Getting ready for the Demon King fight.")

    def prepare_fight_state(self):
        """Let's prepare the fight"""
        screenshot, window_location = capture_window()

        if find(vio.apply, screenshot):
            print("We haven't successfully opened the DK fight, let's try again...")
            self.current_state = States.OPEN_DK
            return

        self._click_difficulty(screenshot, window_location)

        if find(vio.startbutton, screenshot):
            self.current_state = States.FIGHTING
            print("Starting the Demon King fight.")

    def store_unit_types(self):
        """Let's store the colors for each unit in our dictionary..."""
        unit_colors_team_a = determine_unit_types(team_count=2)
        DemonKingFarmer.unit_colors = unit_colors_team_a
        print(f"Stored these unit types: {[utype.name for utype in DemonKingFarmer.unit_colors]}")

    def fighting_state(self):
        """Currently fighting... We should be using the DK fighter"""

        screenshot, window_location = capture_window()

        # We may need to restore stamina
        if find(vio.stamina_pot, screenshot) and find_and_click(vio.restore_stamina, screenshot, window_location):
            IFarmer.stamina_pots += 1
            logger.info(f"We've used {IFarmer.stamina_pots} stamina pots")
            return

        if find(vio.startbutton, screenshot) and (
            self.dk_fighting_thread is None or not self.dk_fighting_thread.is_alive()
        ):
            print("Let's store unit types...")
            self.store_unit_types()

        find_and_click(vio.startbutton, screenshot, window_location)
        find_and_click(vio.skip, screenshot, window_location)

        with IFarmer._lock:
            # Lock necessary, such that `fight_complete_callback` and the next `if` don't happen simultaneously
            if (
                self.dk_fighting_thread is None or not self.dk_fighting_thread.is_alive()
            ) and self.current_state == States.FIGHTING:
                print("Let's start the DK fight!")
                self.fighter.prepare_for_new_fight()
                self.dk_fighting_thread = threading.Thread(
                    target=self.fighter.run, daemon=True, args=(DemonKingFarmer.unit_colors,)
                )
                self.dk_fighting_thread.start()

    def fight_complete_callback(self, victory: bool = None):
        """Callback called by the DemonKingFighter when the fight is over (because we won or lost)"""

        with IFarmer._lock:
            if victory:
                DemonKingFarmer.num_clears += 1
                print(f"Fight complete! Cleared DK {DemonKingFarmer.num_clears} times.")
                print("[CLEAR]")
                if DemonKingFarmer.num_clears >= self.max_clears:
                    print("We've cleared the DK enough times, stopping the farming.")
                    self.current_state = States.EXIT_FARMER
                    return
            else:
                print("We lost :(")
                print("[LOSS]")

            self.current_state = States.GOING_TO_DK

    def run(self):

        self.run_state_loop(
            {
                States.GOING_TO_DK: self.going_to_dk_state,
                States.OPEN_DK: self.open_dk_state,
                States.PREPARE_FIGHT: self.prepare_fight_state,
                States.FIGHTING: self.fighting_state,
                States.EXIT_FARMER: self.exit_farmer_state,
            },
            login_return_state=States.GOING_TO_DK,
            sleep_seconds=0.5,
        )
