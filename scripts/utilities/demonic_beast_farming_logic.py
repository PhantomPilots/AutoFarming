import abc
import threading
from enum import Enum

import cv2
import numpy as np
import pyautogui as pyautogui
import utilities.vision_images as vio
from utilities.app_config import get_minutes_to_wait_before_login
from utilities.coordinates import Coordinates
from utilities.general_farmer_interface import CHECK_IN_HOUR, IFarmer
from utilities.general_fighter_interface import FightingStates, IFighter
from utilities.image_assets import GameVersion, get_default_image_asset_resolver
from utilities.logging_utils import LoggerWrapper
from utilities.utilities import (
    capture_window,
    crop_region,
    drag_im,
    find,
    find_and_click,
    find_floor_coordinates,
    navigate_to_demonic_beast,
    screenshot_testing,
)

logger = LoggerWrapper("DBLogger", log_file="demonic_beast_logger.log")


class States(Enum):
    GOING_TO_DB = 0
    SET_PARTY = 1
    READY_TO_FIGHT = 2
    FIGHTING_FLOOR = 3
    RESETTING_DB = 4
    EXIT_FARMER = 5


class DemonicBeastFarmer(IFarmer):

    current_floor = 1
    cycle_length = 3

    # Keep completed cycles across farmer recovery.
    num_clears = 0
    num_victories = 0
    num_losses = 0

    def __init__(
        self,
        starting_state=States.GOING_TO_DB,
        max_stamina_pots="inf",
        max_clears="inf",
        demonic_beast_image: vio.Vision | None = None,
        reset_after_defeat=False,
        password: str | None = None,
        do_dailies=False,
        do_daily_pvp=True,
        logger=logger,
    ):
        super().__init__(do_daily_pvp=do_daily_pvp)

        # NOTE: In derived classes, make sure to initialize a `self.fighter` instance with the desired fighter and battle strategy

        # Store the account password in this instance if given
        if password:
            IFarmer.password = password
            print("Stored the account password locally in case we need to log in again.")
            print(f"We'll wait {get_minutes_to_wait_before_login()} mins. before attempting a log in.")

        # In case we want to do dailies at the specified hour
        IFarmer.do_dailies = do_dailies
        if do_dailies:
            print(f"We'll stop farming DemonicBeast at {CHECK_IN_HOUR} PT to do our dailies!")

        # Save the image we want
        self.db_image = demonic_beast_image

        # Save the logger
        self.logger = logger

        # After we lose, should we reset the Demonic Beast?
        self.reset_after_defeat = reset_after_defeat
        if reset_after_defeat:
            print("We're gonna reset the DB if we lose.")

        # Initialize the current state
        self.current_state = starting_state

        # Placeholder for the fight thread
        self.fight_thread = None

        # Ending conditions:
        # * One will just stop using stamina pots and wait till enough stamina is available.
        # * The other stops farming after the requested number of completed cycles.
        self.max_stamina_pots = float(max_stamina_pots)
        if self.max_stamina_pots < float("inf"):
            print(f"We're gonna use at most {self.max_stamina_pots} stamina pots.")

        self.max_clears = float(max_clears)
        if self.max_clears < float("inf"):
            print(f"We'll stop after {int(self.max_clears)} clears.")

        # For the login/dailies
        IFarmer.daily_farmer.add_complete_callback(self.dailies_complete_callback)

    def exit_message(self):
        self.logger.info(
            f"We completed {DemonicBeastFarmer.num_clears} cycles, won {DemonicBeastFarmer.num_victories} floors, and lost {DemonicBeastFarmer.num_losses} fights."
        )
        self.logger.info(f"We used {IFarmer.stamina_pots} stamina pots.")

        self.print_defeats()

    def beast_navigation_images(self):
        """Let extensions add their own selector to the shared beast order."""
        return None

    def is_fight_loading_screen(self, screenshot) -> bool:
        """Let extensions recognize an additional fight loading screen."""
        return bool(find(vio.db_loading_screen, screenshot))

    def going_to_db_state(self):
        """This should be the original state. Let's go to the Demonic Beast menu"""
        screenshot, window_location = capture_window()

        # Limit generic reset-popup detection to the outer entry/reset path; between-floor states can show normal battle skip UI.
        if DemonicBeastFarmer.current_floor == 1 and self._handle_daily_reset_entrypoint(screenshot, window_location):
            return

        # First of all, check whether it's time to do our dailies!
        if self.check_for_dailies():
            return
        self.maybe_reset_daily_checkin_flag()

        for button in (vio.battle_menu, vio.weekly, vio.demonic_beast):
            threshold = 0.6 if button is vio.battle_menu else 0.7
            if find_and_click(button, screenshot, window_location, threshold=threshold, sleep_time=0.2):
                return

        # First fight of the week
        if find_and_click(vio.challenge_restrictions_removed, screenshot, window_location, sleep_time=0.2):
            return

        # Use the visible beast's position to move toward our target.
        if find(vio.demonic_beast_battle, screenshot):
            if navigate_to_demonic_beast(
                self.db_image, screenshot, window_location, ordered_beasts=self.beast_navigation_images()
            ):
                find_and_click(self.db_image, screenshot, window_location, sleep_time=0.2)
            return

        if DemonicBeastFarmer.current_floor == 1 and find(vio.floor_3_cleared_db, screenshot):
            print("Detected floor cleared image, moving to RESETTING_DB...")
            self.current_state = States.RESETTING_DB
            return

        if find(vio.empty_party, screenshot) or find(vio.save_party, screenshot):
            # We have to set the party.
            print("Setting up the team.")
            self.current_state = States.SET_PARTY

        elif find(vio.available_floor, screenshot, threshold=0.8):
            # We're in the Bird screen, but assuming the party is set. Go to READY FIGHT FLOOR 1 state!
            print("Getting ready to fight.")
            self.current_state = States.READY_TO_FIGHT
        else:
            # Recover from confirmation popups when no navigation screen was recognized.
            find_and_click(vio.ok_main_button, screenshot, window_location, sleep_time=0.2)

    def set_party_state(self):

        screenshot, window_location = capture_window()

        if find_and_click(vio.ok_main_button, screenshot, window_location, sleep_time=0.2):
            # We're ready to start fighting floor 1!
            print("Getting ready to fight.")
            self.current_state = States.READY_TO_FIGHT
            return

        # Click on "set party"
        if find_and_click(vio.empty_party, screenshot, window_location, sleep_time=0.2):
            return

        # Save the party
        find_and_click(vio.save_party, screenshot, window_location, sleep_time=0.2)

    @staticmethod
    def _floor_search_image(screenshot: np.ndarray) -> np.ndarray:
        if get_default_image_asset_resolver().game_version is GameVersion.JAPAN:
            return screenshot[: screenshot.shape[0] // 2, :]
        return crop_region(screenshot, Coordinates.get_coordinates("floor_region"))

    @staticmethod
    def _japan_floor_match(floor_img_region: np.ndarray, floor_images: tuple, threshold: float) -> int:
        """Choose the strongest JP floor match when similar labels both pass the threshold."""
        best_floor = -1
        best_score = threshold
        for floor, floor_image in floor_images:
            for needle in floor_image.needle_imgs:
                if needle.shape[0] > floor_img_region.shape[0] or needle.shape[1] > floor_img_region.shape[1]:
                    continue
                _, score, _, _ = cv2.minMaxLoc(cv2.matchTemplate(floor_img_region, needle, cv2.TM_CCOEFF_NORMED))
                if score >= threshold and (best_floor == -1 or score > best_score):
                    best_floor, best_score = floor, score
        return best_floor

    def determine_db_floor(self, screenshot: np.ndarray, threshold=0.9) -> int:
        """Determine the Demonic Beast floor"""
        # sourcery skip: assign-if-exp, reintroduce-else
        floor_img_region = self._floor_search_image(screenshot)

        # display_image(floor_img_region)
        # screenshot_testing(floor_img_region, vio.floor2, threshold=threshold)

        # Default
        db_floor = -1

        if get_default_image_asset_resolver().game_version is GameVersion.JAPAN:
            db_floor = self._japan_floor_match(
                floor_img_region,
                ((2, vio.floor2), (3, vio.floor3), (1, vio.floor1)),
                threshold,
            )
        elif find(vio.floor2, floor_img_region, threshold=threshold):
            db_floor = 2
        elif find(vio.floor3, floor_img_region, threshold=threshold):
            db_floor = 3
        elif find(vio.floor1, floor_img_region, threshold=threshold):
            db_floor = 1

        if db_floor > self.cycle_length:
            db_floor = -1

        print(f"We're gonna fight floor {db_floor}.")

        return db_floor

    def on_ready_to_fight_before_start(self, screenshot) -> bool:
        """Let each farmer inspect the team before starting a valid floor."""
        return True

    def proceed_to_floor_state(self):
        """Start the floor fight!"""

        screenshot, window_location = capture_window()

        if self.is_fight_loading_screen(screenshot):
            print("Starting the floor fight.")
            self.current_state = States.FIGHTING_FLOOR
            return

        # Get the floor coordinates of the available floor, and click on the corresponding floor
        if floor_coordinates := find_floor_coordinates(screenshot):
            if find_and_click(
                vio.available_floor,
                screenshot,
                window_location,
                point_coordinates=floor_coordinates,
                threshold=0.8,
                sleep_time=0.2,
            ):
                return

        # We may need to restore stamina
        if (
            IFarmer.stamina_pots < self.max_stamina_pots
            and find(vio.stamina_pot, screenshot)
            and find_and_click(vio.restore_stamina, screenshot, window_location, sleep_time=0.2)
        ):
            # Keep track of how many stamina pots we used
            IFarmer.stamina_pots += 1
            return
        elif find(vio.restore_stamina, screenshot):
            print(f"We reached the max number of {self.max_stamina_pots} stamina pots, not restoring stamina.")

        if find(vio.startbutton, screenshot):
            # We can determine the floor number!
            with IFarmer._lock:
                DemonicBeastFarmer.current_floor = self.determine_db_floor(screenshot)

            # We need to reset the DB fighter if we entered the wrong floor
            if DemonicBeastFarmer.current_floor == -1:
                print("We entered the wrong floor! Resetting DB...")
                if find_and_click(vio.back, screenshot, window_location, sleep_time=0.2):
                    self.current_state = States.RESETTING_DB
                return

            if not self.on_ready_to_fight_before_start(screenshot):
                return

            find_and_click(vio.startbutton, screenshot, window_location, sleep_time=0.2)
            return

        find_and_click(vio.ok_main_button, screenshot, window_location, sleep_time=0.2)

    def fighting_floor(self):
        """This state contains the entire fight."""

        screenshot, window_location = capture_window()

        # Skip the Demonic Beast screen
        find_and_click(vio.skip, screenshot, window_location, threshold=0.6)

        # In case we see a 'Close' pop-up
        find_and_click(vio.close, screenshot, window_location, threshold=0.8)

        # If first reward
        find_and_click(vio.first_reward, screenshot, window_location)

        # Set the fight thread ONLY if we haven't changed the current state (due to a callback, for instance!)
        if (self.fight_thread is None or not self.fight_thread.is_alive()) and (
            self.current_state == States.FIGHTING_FLOOR
        ):
            self.fighter.prepare_for_new_fight()
            self.fight_thread = threading.Thread(
                target=self.fighter.run, daemon=True, args=(DemonicBeastFarmer.current_floor,)
            )
            self.fight_thread.start()
            print("DemonicBeast fighter started!")

        # Keep the result even if we missed the loading screen after the fight.
        if self.current_state == States.FIGHTING_FLOOR and find(vio.available_floor, screenshot, threshold=0.9):
            with IFarmer._lock:
                if self.current_state != States.FIGHTING_FLOOR:
                    return
                fighter, fight_thread = self.fighter, self.fight_thread
                result_state = fighter.current_state
                phase = IFighter.current_phase
            print("Back at the floor menu. Finishing the fighter.")
            fighter.stop_fighter()
            fight_thread.join()

            # The fighter may have reported its result while it was stopping.
            if self.current_state != States.FIGHTING_FLOOR:
                return
            if result_state in (FightingStates.FIGHTING_COMPLETE, FightingStates.DEFEAT):
                self.fight_complete_callback(victory=result_state == FightingStates.FIGHTING_COMPLETE, phase=phase)
            else:
                self.current_state = States.READY_TO_FIGHT

    def _record_fight_result(self, victory, phase, beast_name=None) -> bool:
        """Record one fight under the farmer lock and report whether its cycle finished."""
        prefix = f"{beast_name} " if beast_name else ""
        if victory:
            DemonicBeastFarmer.num_victories += 1
            print(f"{prefix}Floor {DemonicBeastFarmer.current_floor} complete!")
            cycle_complete = DemonicBeastFarmer.current_floor == self.cycle_length
            DemonicBeastFarmer.current_floor = 1 if cycle_complete else DemonicBeastFarmer.current_floor + 1
            if cycle_complete:
                DemonicBeastFarmer.num_clears += 1
                print("[CLEAR]")
            return cycle_complete

        print(f"The {beast_name or 'Demonic Beast'} fighter told me we lost... :/")
        DemonicBeastFarmer.num_losses += 1
        IFarmer.dict_of_defeats[f"{prefix}Floor {DemonicBeastFarmer.current_floor} Phase {phase}"] += 1
        if self.reset_after_defeat:
            DemonicBeastFarmer.current_floor = 1
        print("[LOSS]")
        return False

    def fight_complete_callback(self, victory=True, phase="unknown"):
        """Continue between floors and reset or stop after a completed cycle."""
        with IFarmer._lock:
            cycle_complete = self._record_fight_result(victory, phase)
            if cycle_complete:
                if DemonicBeastFarmer.num_clears >= self.max_clears:
                    print("We've reached the requested clears. Stopping the farmer.")
                    self.current_state = States.EXIT_FARMER
                else:
                    print("Cycle complete. Resetting the Demonic Beast.")
                    self.current_state = States.RESETTING_DB
            elif not victory and self.reset_after_defeat:
                self.current_state = States.RESETTING_DB
            else:
                self.current_state = States.GOING_TO_DB
            self.exit_message()

    def resetting_db_state(self):
        """Reset the Demonic Beast after a completed cycle or a defeat."""

        screenshot, window_location = capture_window()

        # Click on the confirmation window...
        if find_and_click(vio.ok_main_button, screenshot, window_location) or find(vio.set_db_party, screenshot):
            # Scroll down slightly so the floor image becomes detectable again
            drag_im((530, 530), (530, 430), window_location, sleep_after_click=0.1, drag_duration=0.4)
            print("Returning to the Demonic Beast menu.")
            self.current_state = States.GOING_TO_DB
            return

        # Click on the 'reset' button
        find_and_click(vio.reset_demonic_beast, screenshot, window_location, threshold=0.6)

    def dailies_complete_callback(self):
        """The dailies thread told us we're done with all the dailies, go back to regular farming"""
        with IFarmer._lock:
            print("All dailies complete! Going back to farming DemoncBeast.")
            IFarmer.dailies_thread = None
            self.current_state = States.GOING_TO_DB

    def run(self):

        self.run_state_loop(
            {
                States.GOING_TO_DB: self.going_to_db_state,
                States.SET_PARTY: self.set_party_state,
                States.READY_TO_FIGHT: self.proceed_to_floor_state,
                States.FIGHTING_FLOOR: self.fighting_floor,
                States.RESETTING_DB: self.resetting_db_state,
                States.EXIT_FARMER: self.exit_farmer_state,
            },
            login_return_state=States.GOING_TO_DB,
            sleep_seconds=0.6,
        )
