from utilities.vision import MultiVision, Vision

# TODO:

# General images
run_game = MultiVision(
    "run_game.png",
    "run_game_2.png",
    image_name="Run game",
)
update_game_ok = Vision("outside\\ok_update_game.png")
password = Vision("password.png")
sync_code = Vision("sync_code.png")
server_cancel = MultiVision(
    "server_cancel.png",
    image_name="server_cancel",
)
connection_confrm_expired = Vision("connection_confirmation_expired.png")
again = Vision("again.png")
lock = Vision("lock.png")
restore_stamina = Vision(
    "stamuse.png",
    image_name="restore stamina",
)
startbutton = Vision("start.png")
skip = MultiVision(
    "skip.png",
    "demonic_beasts\\skip_masked.png",
    image_name="Skip",
)
reconnect = Vision("reconnect.png")
restart = Vision("restart.png")
result = Vision("result.png")
mission = Vision("mission.png")
reset = Vision("daily_reset.jpg")
random = Vision("random.png")
apply = MultiVision(
    "apply.png",
    "demon_king\\apply_dk.png",
    "apply_dark.png",  # big Apply on a dark background (Supreme Deity / Demon King, first run of the week)
    image_name="apply",
)
back = Vision("back.png")
equipment = Vision("equipment.png")
auto_repeat_on = Vision("auto_repeat_on.png")
auto_repeat_off = Vision("auto_repeat_off.png")
tavern = Vision("tavern.png")
fs_dungeon = Vision("fs_dungeon.png")
high_grade_equipment = Vision("high_grade_equipment.png")
empty_card_slot = Vision("empty_card_slot.png")
empty_card_slot_2 = Vision("empty_card_slot_2.png")
bronze_card = Vision("bronze_card.png")
silver_card = Vision("silver_card.png")
gold_card = Vision("gold_card.png")
# Clean star-strip templates recut from live Bird Floor 4 captures, used by the
# Bird Floor 4 strategy's argmax rank reader (the shipped ones above no longer
# match the current emblem art / score too low for the fixed 0.7 threshold).
bird_rank_bronze = Vision("bird_rank_bronze.png")
bird_rank_silver = Vision("bird_rank_silver.png")
bird_rank_gold = Vision("bird_rank_gold.png")
# Extra GOLD star-strip sample cut from a real gold Lillia AOE (dogs F4). The bird gold
# template generalizes poorly to the Lillia card's gold stars (~0.44), so the gold drain
# was misread as silver/ult; the rank reader takes the MAX across all gold templates.
rank_gold_lillia = Vision("rank_gold_lillia.png")
pause = Vision("pause.png")
forfeit = Vision("forfeit.png")
try_again = Vision("try_again.png")  # pause menu: restart the same battle
try_again_confirm = Vision("try_again_confirm.png")  # green "Try Again" on the "start over?" confirm popup
tavern_loading_screen = Vision("tavern_loading_screen.png")
card_slot = Vision("card_slot.png")
close = Vision("close.png")
knighthood = Vision("knighthood.png")
check_in = Vision("check_in.png")
check_in_reward = Vision("check_in_reward.png")
check_in_complete = Vision("check_in_complete.png")
battle_menu = Vision("battle_menu.jpg")
# The Battle button in the tavern (newer look), the Weekly tab of the Battle menu, and its Demonic Beast Battle entry
battle_menu_button = Vision("battle_menu_button.png")
battle_icon = Vision("battle_icon.png")  # only the swords: no text, no "!" badge, no tavern background
weekly_tab = Vision("weekly_tab.png")
daily = Vision("daily.png")  # Battle menu "Daily" tab button (from the original repo)
weekly = Vision("weekly.png")  # Battle menu "Weekly" tab button (from the original repo)
death_match = Vision("demons\\death_match.png")
demonic_beast_battle_entry = Vision("demonic_beasts\\demonic_beast_battle_entry.png")
cancel = Vision("cancel.png")
skill_locked = Vision("skill_locked.png", text_scales=(0.92, 0.95, 0.89))
victory = MultiVision(
    "victory.png",
    "demonic_beasts\\db_victory.png",
    image_name="victory",
)
global_server = Vision("global_server.png")
yes = Vision("yes.png")
start_quest = Vision("start_quest.png")
essette_shop = Vision("essette_shop.png")
duplicate_connection = MultiVision(
    "duplicate_connection.png",
    "simultaneous_logins.png",
    image_name="duplicate_connection",
)
cross = MultiVision(
    "cross.png",
    "dailies\\big_cross.png",
    image_name="cross",
)
pause_fight = Vision("pause_fight.png")
continue_fight = Vision("continue.png")
annoying_chat_popup = Vision("annoying_chat_popup.png")
change_stats = MultiVision(
    "change_again.png",
    "change_stats.png",
    image_name="Change stats",
)

# Gold farming
gold_dungeon = Vision("gold_dungeon\\gold_dungeon.png")
gold_dungeon_daily = Vision("gold_dungeon\\gold_dungeon_daily.png")  # "Gold Dungeon" card label, Battle > Daily
sixth_floor = Vision("gold_dungeon\\6th_floor.png")

# SA coin farmer
clock_tower = Vision("sa_coin_dungeon\\clock_tower.png")
clock_tower_floor = Vision("sa_coin_dungeon\\clock_tower_floor.png")
sa_coin = Vision("sa_coin.png")
sa_boss = Vision("sa_coin_dungeon\\sa_boss_hp.png")
chest = Vision("sa_coin_dungeon\\chest.png")
chest_bronze = Vision("sa_coin_dungeon\\chest_bronze.png")
chest_silver = Vision("sa_coin_dungeon\\chest_silver.png")
chest_gold = Vision("sa_coin_dungeon\\chest_gold.png")
fs_loading_screen = Vision("fs_loading_screen.png")
fs_dungeon_lock = Vision("sa_coin_dungeon\\fs_dungeon_lock.png")
finished_auto_repeat_fight = Vision("finished_auto_repeat_fight.png")
sa_coin_dungeon_menu = Vision("sa_coin_dungeon\\coin_dungeon.png")
sa_tower_of_chaos = Vision("sa_coin_dungeon\\tower_of_chaos.png")
sa_broken_clock_tower = Vision("sa_coin_dungeon\\broken_clock_tower.png")
sa_no_keys = Vision("sa_coin_dungeon\\no_keys.png")


# Equipment farming
auto_repeat_ended = Vision("equipment\\auto_repeat_ended.png")

# Demonic beasts
floor1 = Vision("demonic_beasts\\floor1.png")
floor2 = Vision("demonic_beasts\\floor2.png")
floor3 = Vision("demonic_beasts\\floor3.png")
phase_1 = Vision("demonic_beasts\\phase_1.png")
phase_2 = Vision("demonic_beasts\\phase_2.png")
phase_3 = Vision("demonic_beasts\\phase_3.png")
phase_3_dogs = Vision("dogs\\phase_3_dogs.png")
phase_4 = Vision("demonic_beasts\\phase_4.png")
db_victory = Vision("demonic_beasts\\db_victory.png", text_scales=(0.92, 0.95, 0.89))
demonic_beast_battle = Vision("demonic_beasts\\demonic_beast_battle.png")
set_db_party = Vision("demonic_beasts\\set_party.png")
extra_clear = Vision("demonic_beasts\\extra.png")

# For Bird farming
demonic_beast = MultiVision(
    "demonic_beasts\\creature_nest.png",
    "demonic_beasts\\demonic_beast_new.png",  # new battle menu look (from the original repo)
    image_name="demonic_beast",
)
hraesvelgr = Vision("demonic_beasts\\hraesvelgr.png")
empty_party = Vision("demonic_beasts\\empty_party.png")
save_party = Vision("demonic_beasts\\save_party.png")
skip_bird = Vision("demonic_beasts\\skip_masked.png")
# Surtr has its own loading screen (the beast's fight info carries over between Hall of Genesis floors)
db_loading_screen = MultiVision(
    "demonic_beasts\\loading_screen.png",
    "surtr\\surtr_loading_screen.png",  # Surtr loading screen: the "previous floor's battle clear info" text
    "surtr\\surtr_loading_screen_gear.png",  # Surtr loading screen: the big gear at the top
    image_name="loading_screen",
)
reset_demonic_beast = Vision("demonic_beasts\\reset_demonic_beast.png")
floor_3_cleared_db = MultiVision(
    # Bird floor 3 cleared images
    "demonic_beasts\\floor_3_cleared_bird.png",
    "demonic_beasts\\floor_3_cleared_2_bird.png",
    "demonic_beasts\\floor_3_cleared_bird_2.png",
    # Deer floor 3 cleared images
    "demonic_beasts\\floor_3_cleared_deer.png",
    "demonic_beasts\\floor_3_cleared_2_deer.png",
    "demonic_beasts\\floor_3_cleared_deer_2.png",
    # Dogs floor 3 cleared images
    "demonic_beasts\\floor_3_cleared_skollandhati_cleaned.png",
    "demonic_beasts\\floor_3_cleared_2_skollandhati.png",
    "demonic_beasts\\floor_3_cleared_skollandhati_cleaned_2.png",
    image_name="floor_3_cleared_db",
)
available_floor = Vision("demonic_beasts\\available_floor.png")
creature_destroyed = Vision("demonic_beasts\\creature_destroyed.png", text_scales=(0.92, 0.95, 0.89))
defeat = Vision("demonic_beasts\\defeat.png", text_scales=(0.92, 0.95, 0.89))
weekly_mission = Vision("demonic_beasts\\lazy_weekly_mission.png")
skollandhati = Vision("demonic_beasts\\skollandhati.png")
guaranteed_reward = Vision("demonic_beasts\\guaranteed_reward.png")
meli_aoe = Vision("demonic_beasts\\meli_aoe.png")
meli_ult = Vision("demonic_beasts\\meli_ult.png")
meli_ampli = Vision("demonic_beasts\\meli_ampli.png")
block_skill_debuf = Vision("demonic_beasts\\block_skill_debuff.png")
evasion = Vision("demonic_beasts\\evasion.png")
stance_active = Vision("demonic_beasts\\stance_active.png")
immortality_buff = Vision("demonic_beasts\\immortality.png")
thor_thunderstorm = Vision("demonic_beasts\\thor_thunderstorm.png")
first_reward = Vision("demonic_beasts\\first_reward.png", text_scales=(0.92, 0.95, 0.89))

# For Deer
eikthyrnir = Vision("deer\\Eikthyrnir.png")
red_buff = MultiVision(
    "deer\\red_buff.png",
    "deer\\red_buff_tiny.png",
    image_name="red_buff",
)
blue_buff = MultiVision(
    "deer\\blue_buff.png",
    "deer\\blue_buff_tiny.png",
    image_name="blue_buff",
)
green_buff = MultiVision(
    "deer\\green_buff.png",
    "deer\\green_buff_tiny.png",
    image_name="green_buff",
)
lv_st = Vision("deer\\lv_st.png")
lv_aoe = Vision("deer\\lv_aoe.png")
lv_ult = Vision("deer\\lv_ult.png")
jorm_1 = Vision("deer\\jorm_1.png")
jorm_2 = Vision("deer\\jorm_2.png")
jorm_ult = Vision("deer\\jorm_ult.png")
# Roxy card art (Deer demonic beast strategies)
roxy_st = Vision("cards\\roxy_st.png")
roxy_aoe = Vision("cards\\roxy_aoe.png")
roxy_ult = Vision("cards\\roxy_ult.png")
escanor_st = Vision("deer\\escanor_st.png")
escanor_aoe = Vision("deer\\escanor_aoe.png")
escanor_ult = Vision("deer\\escanor_ult.png")
# For the new Deer F4 team
thor_1 = Vision("deer\\thor_1.png")
thor_2 = Vision("demonic_beasts\\thor_thunderstorm.png")
thor_ult = Vision("deer\\thor_ult.png")
freyr_1 = Vision("deer\\freyr_1.png")
freyr_2 = Vision("deer\\freyr_2.png")
freyr_ult = Vision("deer\\freyr_ult.png")
meg_1 = Vision("deer\\meg_1.png")
meg_ult = Vision("deer\\meg_ult.png")
hel_1 = Vision("deer\\hel_1.png")
hel_2 = Vision("deer\\hel_2.png")
hel_ult = Vision("deer\\hel_ult.png")
tyr_1 = Vision("deer\\tyr_1.png")
tyr_2 = Vision("deer\\tyr_2.png")
tyr_ult = Vision("deer\\tyr_ult.png")

# For Dogs
freyja_in_team = Vision("dogs\\freyja_in_team.png")
empty_slot_1 = Vision("dogs\\empty_slot_1.png")
empty_slot_2 = Vision("dogs\\empty_slot_2.png")
empty_slot_3 = Vision("dogs\\empty_slot_3.png")
empty_slot_4 = Vision("dogs\\empty_slot_4.png")
empty_slot_5 = Vision("dogs\\empty_slot_5.png")
empty_slot_6 = Vision("dogs\\empty_slot_6.png")
empty_slot_7 = Vision("dogs\\empty_slot_7.png")
empty_slot_8 = Vision("dogs\\empty_slot_8.png")
empty_slot_9 = Vision("dogs\\empty_slot_9.png")
empty_slot_10 = Vision("dogs\\empty_slot_10.png")
empty_slot_11 = Vision("dogs\\empty_slot_11.png")
empty_slot_12 = Vision("dogs\\empty_slot_12.png")
empty_slot_13 = Vision("dogs\\empty_slot_13.png")
empty_slot_14 = Vision("dogs\\empty_slot_14.png")
empty_slot_15 = Vision("dogs\\empty_slot_15.png")
empty_slot_16 = Vision("dogs\\empty_slot_16.png")
empty_slot_17 = Vision("dogs\\empty_slot_17.png")
empty_slot_18 = Vision("dogs\\empty_slot_18.png")
# Dogs Floor 4 + Dogs card templates (Escalin / Thonar). Nasiens: shared nasi_* in Snake section.
escalin_st = Vision("dogs\\escalin_st.png")
escalin_aoe = Vision("dogs\\escalin_aoe.png")
escalin_ult = Vision("dogs\\escalin_ult.png")
thonar_gauge = Vision("dogs\\thonar_gauge.png")
thonar_stance = Vision("dogs\\thonar_stance.png")
thonar_ult = Vision("dogs\\thonar_ult.png")
# Blue Thonar (Dogs F4 blue-thonar/enjin team). stance_cancel works at ANY rank;
# drain_aoe triggers the phase-3 damage-cap gimmick like a GOLD Lillia AOE.
blue_thonar_stance_cancel = Vision("dogs\\blue_thonar_stance_cancel.png")
blue_thonar_drain_aoe = Vision("dogs\\blue_thonar_drain_aoe.png")
blue_thonar_in_team = Vision("dogs\\blue_thonar_in_team.png")
# Enjin DPS cards for the Dogs blue-thonar team — same art as Indura, reused.
enjin_st = Vision("demons\\indura\\enjin_st.png")
enjin_aoe = Vision("demons\\indura\\enjin_aoe.png")
enjin_ult = Vision("demons\\indura\\enjin_ult.png")
lillia_aoe = Vision("dogs\\lillia_aoe.png")
lillia_st = Vision("dogs\\lillia_st.png")
cusack_gauge = Vision("dogs\\cusack_gauge.png")
roxy_in_team = Vision("dogs\\roxy_in_team.png")
lillia_in_team = Vision("dogs\\lillia_in_team.png")
lillia_ult = Vision("dogs\\lillia_ult.png")
meli3k_in_team = Vision("dogs\\meli3k_in_team.png")
bluegow_in_team = Vision("dogs\\bluegow_in_team.png")
gow_atk = Vision("dogs\\gow_atk.png")
gow_debuff = Vision("dogs\\gow_debuff.png")
gow_ult = Vision("dogs\\gow_ult.png")
meli3k_st = Vision("dogs\\meli3k_st.png")
meli3k_aoe = Vision("dogs\\meli3k_aoe.png")
meli3k_ult = Vision("dogs\\meli3k_ult.png")
dogs_escalin_talent = Vision("dogs\\escalin_talent.png")
dogs_left_target_sel = Vision("dogs\\left_target_sel.png")
dogs_right_target_sel = Vision("dogs\\right_target_sel.png")
dogs_right_target_sel2 = Vision("dogs\\right_target_sel2.png")
dogs_p1targetleft = Vision("dogs\\p1targetleft.png")
dogs_freyr_stance_cancel = Vision("dogs\\freyr_stance.png")
dogs_freyr_debuff = Vision("dogs\\freyr_debuff.png")
# Dogs Floor 4 freeze recovery.
freeze_icon = Vision("dogs\\freeze_icon.png")
# In-game Reset button (Dogs Floor 4 Freyja team presses it when phase 1 goes off-script).
reset_button = Vision("dogs\\reset_button.png")

# For Snake
nidhoggr = Vision("snake\\nidhoggr.png")
mael_st = Vision("snake\\mael_st.png")
mael_aoe = Vision("snake\\mael_aoe.png")
mael_ult = Vision("snake\\mael_ult.png")
margaret_st = Vision("snake\\margaret_st.png")
freyja_st = Vision("snake\\freyja_st.png")
freyja_aoe = Vision("snake\\freyja_aoe.png")
freyja_ult = Vision("snake\\freyja_ult.png")
lr_liz_aoe = Vision("snake\\lr_liz_aoe.png")
cha_atk = Vision("snake\\cha_atk.png")
cha_bufrem = Vision("snake\\cha_bufrem.png")
cha_ult = Vision("snake\\cha_ult.png")
jin_aoe = Vision("snake\\jin_aoe.png")
jin_st = Vision("snake\\jin_st.png")
jin_ult = Vision("snake\\jin_ult.png")
urek_atk = Vision("snake\\urek_atk.png")
urek_deb = Vision("snake\\urek_deb.png")
urek_ult = Vision("snake\\urek_ult.png")
# Nasiens (shared by Dogs F4 + Snake)
nasi_heal = Vision("snake\\nasi_heal.png")
nasi_stun = Vision("snake\\nasi_stun.png")
nasi_ult = Vision("snake\\nasi_ult.png")
f2p3_t1 = Vision("snake\\f2p3_t1.png")
snek_suppress = Vision("snake\\snek_suppress.png")
snake_stance = Vision("snake\\snake_stance.png")
snake_f3p2_counter = Vision("snake\\f3p2_counter.png")
extort = Vision("snake\\extort.png")
damage_increase = Vision("snake\\damage_increase.png")
talent_trist = Vision("snake\\talent_trist.png")

# For Rat
ratatoskr = Vision("rat\\ratatoskr.png")
rat_buff = MultiVision(
    "rat\\rat_buff.png",
    "rat\\rat_buff_small.png",
    image_name="rat_buff",
)
damage_reduction = Vision("rat\\damage_reduction.png")
rat_hidden = Vision("rat\\rat_hidden.png")
jorm_bleed = Vision("rat\\jorm_bleed.png")
val_shock = Vision("rat\\val_shock.png")
val_poison = Vision("rat\\val_poison.png")
val_ult = Vision("rat\\val_ult.png")
jorm_buff_rem = Vision("rat\\jorm_buff_rem.png")
kdiane_aoe = Vision("rat\\kdiane_aoe.png")
kdiane_ult = Vision("rat\\kdiane_ult.png")
talent_kd = Vision("rat\\talent_kd.png")
talent_escalin = Vision("rat\\talent_escalin.png")

# For final boss
final_boss_menu = Vision("final_boss\\final_boss_menu.png")
normal_difficulty = Vision("demons\\normal.png", image_name="normal_difficulty")
hard_difficulty = MultiVision(
    "final_boss\\hard_difficulty.png",
    "demons\\hard.png",
    "demon_king\\dk_hard.png",
    image_name="hard_difficulty",
)
extreme_difficulty = MultiVision(
    "final_boss\\extreme_difficulty.png",
    "legendary_boss\\lb_extreme.png",
    "demons\\extreme.png",
    "demon_king\\dk_extreme.png",
    "boss_battle\\boss_floor_extreme.png",
    image_name="extreme_difficulty",
)
hell_difficulty = MultiVision(
    "final_boss\\hell_difficulty.png",
    "legendary_boss\\lb_hell.png",
    "demons\\hell.png",
    "demon_king\\dk_hell.png",
    image_name="hell_difficulty",
)
challenge_difficulty = MultiVision(
    "final_boss\\challenge_difficulty.png",
    "legendary_boss\\lb_challenge.png",
    image_name="challenge_difficulty",
)
chaos_difficulty = Vision("demons\\chaos.png", image_name="chaos_difficulty")
chaos_difficulty_new = Vision("demons\\chaos_new.png")  # new demon difficulty look (from the original repo), not wired in yet
boss_destroyed = Vision("final_boss\\boss_destroyed.png")
boss_results = Vision("final_boss\\boss_results.png")
boss_mission = Vision("final_boss\\boss_mission.png")
episode_clear = Vision("final_boss\\episode_clear.png")
showdown = Vision("final_boss\\showdown.png")
fb_aut_off = Vision("final_boss\\auto_off.png")
failed = Vision("final_boss\\failed.png")

# For Legendary Boss
legendary_boss_menu = Vision("legendary_boss\\legendary_boss_menu.png")
legendary_boss_roxy = Vision("legendary_boss\\lb_roxy.png")
legendary_boss_left_arrow = Vision("legendary_boss\\lb_left.png")
legendary_boss_right_arrow = Vision("legendary_boss\\lb_right.png")
legendary_boss_min_button = Vision("legendary_boss\\lb_min_btn.png")
legendary_boss_final_score = Vision("legendary_boss\\lb_final_score.png")
# Derieri of Purity (Hell): team screen markers, the team's faces (left to right) and Margaret's cards
legendary_boss_derieri_title = Vision("legendary_boss\\lb_derieri_title.png")  # "Derieri of Purity"
legendary_boss_enemy_cc_settings = Vision("legendary_boss\\lb_enemy_cc_settings.png")  # "Enemy CC Settings"
legendary_boss_team_next = Vision("legendary_boss\\lb_team_next.png")  # arrow right of "Team x": next saved team
legendary_boss_unit_ellie = Vision("legendary_boss\\lb_unit_ellie.png")
legendary_boss_unit_violet = Vision("legendary_boss\\lb_unit_violet.png")
legendary_boss_unit_margaret = Vision("legendary_boss\\lb_unit_margaret.png")
legendary_boss_unit_ellatte = Vision("legendary_boss\\lb_unit_ellatte.png")
lb_margaret_card_blue = Vision("legendary_boss\\lb_margaret_card_blue.png")
lb_margaret_card_pink = Vision("legendary_boss\\lb_margaret_card_pink.png")
lb_margaret_ult = Vision("legendary_boss\\lb_margaret_ult.png")  # STILL TO CAPTURE
lb_violet_st = Vision("legendary_boss\\lb_violet_st.png")  # Violet's Midnight Pirouette as it shows in this fight

# For demon farming
boss_menu = Vision("demons\\demons.jpg")
daily_menu = Vision("demons\\daily_tab.png")
death_match_menu = Vision("demons\\death_match.png")
leave_preparation = Vision("demons\\leave_preparation.png")
leave_preparation_ok = Vision("demons\\leave_preparation_ok.png")
red_demon = Vision("demons\\red_demon.png")
gray_demon = Vision("demons\\gray_demon.png")
crimson_demon = Vision("demons\\crimson_demon.png")
bell_demon = Vision("demons\\bell_demon.png")
og_demon = Vision("demons\\og_demon.png")
indura_demon = Vision("demons\\indura_demon.png")
accept_invitation = Vision("demons\\accept.png")
real_time = Vision("demons\\RT.png")
cancel_realtime = Vision("demons\\cancel.png")
demons_loading_screen = Vision("demons\\demons_loading_screen.png")
preparation_incomplete = Vision("demons\\preparation_incomplete.png")
cancel_preparation = Vision("demons\\cancel_preparation.png")
demons_auto = Vision("demons\\auto.jpg")
demons_destroyed = Vision("demons\\demons_destroyed.png")
# Popup shown after the daily reset: Enter -> Skip Ticket -> Use
reset_enter = Vision("demons\\reset_enter.png")
reset_skip_ticket = Vision("demons\\reset_skip_ticket.png")
reset_use_skip_ticket = Vision("demons\\reset_use_skip_ticket.png")
reset_quest_info = Vision("demons\\reset_quest_info.png")  # Results screen after the auto clear
# For Indura
king_att = Vision("demons\\king_att.png")
indura_empty_slot = Vision("demons\\indura_empty_slot.png")
melee_evasion = Vision("demons\\melee_evasion.png")
ranged_evasion = Vision("demons\\ranged_evasion.png")
oxidize_indura = Vision("demons\\oxidize_indura.png")
lancelot_unit = Vision("demons\\lancelot_unit.png")
alpha_unit = Vision("demons\\alpha_unit.png")
new_freyr_unit = Vision("demons\\new_freyr_unit.png")
mini_king = Vision("demons\\mini_king.png")
mini_heal = Vision("demons\\mini_heal.png")
mini_beta_buf = Vision("demons\\mini_beta_buf.png")
# Slot-size Freyr stance-cancel (freyr_att in the played-card strip).  The
# hand-size template under-matches the smaller slot art, so the Indura human
# strategy detects an ally's Freyr stance cancel with this dedicated mini.
mini_freyr_cancel = Vision("demons\\mini_freyr_cancel.png")
indura_tier = Vision("demons\\indura_tier.png")  # For phase 2 of Chaos!
alpha_ult = Vision("demons\\alpha_ult.png")
alpha_buff = Vision("demons\\alpha_buff.png")
lance_att = Vision("demons\\lance_att.png")
alpha_att = Vision("demons\\alpha_att.png")
indura_jin_st = Vision("demons\\indura\\jin_st.png")
indura_jin_aoe = Vision("demons\\indura\\jin_aoe.png")
indura_jin_ult = Vision("demons\\indura\\jin_ult.png")
indura_sho_att = Vision("demons\\indura\\sho_att.png")
indura_sho_aoe = Vision("demons\\indura\\sho_aoe.png")
indura_sho_ult = Vision("demons\\indura\\sho_ult.png")
indura_freyr_att = Vision("demons\\indura\\freyr_att.png")
indura_freyr_aoe = Vision("demons\\indura\\freyr_aoe.png")
indura_freyr_ult = Vision("demons\\indura\\freyr_ult.png")
indura_ban_att = Vision("demons\\indura\\ban_att.png")
indura_ban_aoe = Vision("demons\\indura\\ban_aoe.png")
indura_ban_ult = Vision("demons\\indura\\ban_ult.png")
# Roxy cards
indura_roxy_att = Vision("demons\\indura\\roxy_att.png")
indura_roxy_aoe = Vision("demons\\indura\\roxy_aoe.png")
indura_roxy_ult = Vision("demons\\indura\\roxy_ult.png")
# Mikasa cards (sub unit — enters only when a front unit falls)
indura_mikasa_att = Vision("demons\\indura\\mikasa_att.png")
indura_mikasa_debuff = Vision("demons\\indura\\mikasa_debuff.png")
indura_mikasa_ult = Vision("demons\\indura\\mikasa_ult.png")
# Enjin cards (replaces Ban; enjin_st/att triggers his overheat passive at 3 stacks)
indura_enjin_att = Vision("demons\\indura\\enjin_st.png")
indura_enjin_aoe = Vision("demons\\indura\\enjin_aoe.png")
indura_enjin_ult = Vision("demons\\indura\\enjin_ult.png")
# Odin / Gawain cards (Unknown-race comp: Odin / Blue Freyr / Gawain + backline).
# Both units share the same layout: st = MELEE single target, aoe = RANGED, plus an ult.
odin_st = Vision("demons\\indura\\odin_st.png")
odin_aoe = Vision("demons\\indura\\odin_aoe.png")
odin_ult = Vision("demons\\indura\\odin_ult.png")
gawain_st = Vision("demons\\indura\\gawain_st.png")
gawain_aoe = Vision("demons\\indura\\gawain_aoe.png")
gawain_ult = Vision("demons\\indura\\gawain_ult.png")

# Guild Boss
knighthood_boss = Vision("guild_boss\\knighthood_boss.png")
# Its entry in the Weekly tab of the Battle menu
knighthood_boss_battle_entry = Vision("guild_boss\\knighthood_boss_battle_entry.png")
belgius_hel = Vision("guild_boss\\belguis_hel.png")
kh_rank = Vision("guild_boss\\knighthood_rank.png")
# Team picking on the boss's team screen: the bot always uses the team named "KH Boss"
team_list_button = Vision("guild_boss\\team_list_button.png")  # "Team List x/15" button (left part, no number)
kh_team_title = Vision("guild_boss\\kh_team_title.png")  # team name "KH Boss" shown above the units
select_team_button = Vision("guild_boss\\select_team_button.png")  # green "Select Team" in the Team List popup
kh_boss_list_name = Vision("guild_boss\\kh_boss_list_name.png")  # noqa
team_list_title = Vision("guild_boss\\team_list_title.png")  # "Team List" title of the popup  # "KH Boss" row name inside the Team List popup

# SP dungeons (Fort Solgres, Daily tab): Evolution / Enhancement, always with the team "FS Farm"
evolution_dungeon_entry = Vision("sp_dungeon\\evolution_dungeon_entry.png")
enhancement_dungeon_entry = Vision("sp_dungeon\\enhancement_dungeon_entry.png")
battle_menu_season_tab = Vision("sp_dungeon\\battle_menu_season_tab.png")  # "Season/Event" tab label (not selected)
sp_dungeon_title = Vision("sp_dungeon\\sp_dungeon_title.png")  # "SP Dungeon (Fort Solgres)" floor list title
fs_floor_row_label = Vision("sp_dungeon\\fs_floor_row_label.png")  # "Fort Solgres" label on each floor row
auto_repeat_settings_title = Vision("sp_dungeon\\auto_repeat_settings_title.png")  # "Auto Repeat Settings" window title
auto_repeat_gear = Vision("sp_dungeon\\auto_repeat_gear.png")  # gear left of the Auto Repeat button (opens its settings)
fs_farm_team_title = Vision("sp_dungeon\\fs_farm_team_title.png")  # team name "FS Farm" on the team screen
fs_farm_list_name = Vision("sp_dungeon\\fs_farm_list_name.png")  # "FS Farm" row name in the Team List popup

# Training Grotto (Battle > Weekly): Open > Bulk Auto Clear
training_grotto_entry = Vision("training_grotto\\training_grotto_entry.png")
grotto_result_bulk_note = Vision("training_grotto\\grotto_result_bulk_note.png")  # result: "Bulk Auto Clear will not provide EXP"
grotto_result_title = Vision("training_grotto\\grotto_result_title.png")  # result: "RESULT"
grotto_open_key = Vision("training_grotto\\grotto_open_key.png")  # entrance "Open" button that costs a key
grotto_enter = Vision("training_grotto\\grotto_enter.png")  # entrance "Enter" button
grotto_auto_use_unchecked = Vision("training_grotto\\grotto_auto_use_unchecked.png")  # empty Auto Use box
grotto_auto_salvage_off = Vision("training_grotto\\grotto_auto_salvage_off.png")  # Auto Salvage icon showing Off
grotto_title = Vision("training_grotto\\grotto_title.png")  # entrance screen (Open / Enter button)
grotto_bulk_auto_clear = Vision("training_grotto\\grotto_bulk_auto_clear.png")  # button inside the grotto
grotto_bulk_popup_title = Vision("training_grotto\\grotto_bulk_popup_title.png")
grotto_auto_use_checked = Vision("training_grotto\\grotto_auto_use_checked.png")
grotto_auto_use_text = Vision("training_grotto\\grotto_auto_use_text.png")
grotto_auto_salvage_on_text = Vision("training_grotto\\grotto_auto_salvage_on_text.png")
grotto_start_auto_clear = Vision("training_grotto\\grotto_start_auto_clear.png")
grotto_result_note = Vision("training_grotto\\grotto_result_note.png")
auto_salvage_settings_title = MultiVision(
    "training_grotto\\auto_salvage_settings_title.png",
    "training_grotto\\auto_salvage_settings_title_new.png",
    image_name="auto_salvage_settings_title",
)
auto_salvage_apply = Vision("training_grotto\\auto_salvage_apply.png")

# Demon King
demon_king = MultiVision(
    "demon_king\\demon_king.png",
    "demon_king\\demon_king_new.png",  # New game GUI (Battle > Weekly)
    image_name="demon_king",
)
x3 = Vision("demon_king\\x3.png")
register_coins = Vision("demon_king\\register_coins.png")
switch_dk_team = Vision("demon_king\\switch_dk_team.png")
stance_counter = Vision("demon_king\\stance.png")
corrosion_stance = Vision("demon_king\\corrosion_stance.png")
lvl_1_rule = Vision("demon_king\\lvl_1.png")
lvl_2_rule = Vision("demon_king\\lvl_2.png")
lvl_3_rule = Vision("demon_king\\lvl_3.png")
speed_rule = Vision("demon_king\\speed_rule.png")
hp_rule = Vision("demon_king\\hp_rule.png")
strength_rule = Vision("demon_king\\strength_rule.png")
# Cards
gelda_card = Vision("demon_king\\gelda_card.png")
cusack_cleave = Vision("demon_king\\cusack_cleave.png")
dk_meli_st = Vision("demon_king\\dk_meli_st.png")
skuld_stance = Vision("demon_king\\skuld_stance.png")
skuld_st = Vision("demon_king\\skuld_st.png")
# Empty card slots
dk_empty_slot = Vision("demon_king\\empty_slot.png")

# Demon King Chaos (dk_chaos_fighting_strategies.py). STILL TO CAPTURE: put the pictures in images/demon_king/chaos/
dk_chaos_difficulty = Vision("demon_king\\chaos\\dk_chaos.png")  # The "Chaos" difficulty button on the DK screen
# Rule turns reuse the Hell rank pictures above (lvl_1_rule / lvl_2_rule / lvl_3_rule)
# Ellie pattern, Team B cards
dk_chaos_diane_sweet_impact = Vision("demon_king\\chaos\\diane_sweet_impact.png")  # Diane skill 1, single target
dk_chaos_diane_diamond_shield = Vision("demon_king\\chaos\\diane_diamond_shield.png")  # Diane's taunt stance
dk_chaos_gowther_interstellar = Vision("demon_king\\chaos\\gowther_interstellar.png")  # Interstellar Intersection, buff
dk_chaos_gowther_vicious_arrow = Vision("demon_king\\chaos\\gowther_vicious_arrow.png")  # -1 enemy ult gauge
dk_target_label = Vision("demon_king\\chaos\\target_label.png")  # "TARGET" under our units: a buff card asks for an ally
dk_target_subaru = Vision("demon_king\\chaos\\target_subaru.png")  # Subaru & Beatrice's portrait in that ally choice
dk_chaos_subaru_partners_attack = Vision("demon_king\\chaos\\subaru_partners_attack.png")  # HP-based single target
dk_chaos_ban_dangerous_block = Vision("demon_king\\chaos\\ban_dangerous_block.png")  # Ban's single target
# Odin pattern
dk_chaos_freyr_blitz_charge = Vision("demon_king\\chaos\\freyr_blitz_charge.png")  # Freyr skill 1, stance cancel
dk_chaos_nasiens_heal = Vision("demon_king\\chaos\\nasiens_heal.png")  # Mist of Recovery

# For dailies
auto_salvage = Vision("dailies\\auto_salvage.png")
go_now = Vision("dailies\\go_now.png")
mail = Vision("dailies\\mail.png")
daily_quest_info = Vision("dailies\\quest_info.png")
daily_result = Vision("dailies\\result.png")
shop = Vision("dailies\\shop.png")
auto_clear = Vision("dailies\\auto_clear.png")
strart_auto_clear = Vision("dailies\\start_auto_clear.png")
max_skip_tickets = Vision("gold_dungeon\\max_clears.png")  # "MAX" button in the skip-ticket (auto-clear) popup
quests = Vision("dailies\\quests.png")
daily_pvp = Vision("dailies\\daily_pvp.png")
daily_boss_battle = Vision("dailies\\daily_boss_battle.png")
daily_fort_solgress = Vision("dailies\\daily_fort_solgress.png")
daily_friendship_coins = Vision("dailies\\daily_friendship_coins.png")
daily_patrol = Vision("dailies\\daily_patrol.png")
daily_vanya_ale = Vision("dailies\\daily_vanya_ale.png")
take_all_rewards = Vision("dailies\\take_all.png")
tasks = Vision("dailies\\tasks.png")
daily_tasks = Vision("dailies\\daily_tasks.png")
daily_complete = Vision("dailies\\complete.png")
fortune_card = Vision("dailies\\fortune_card.png")
blue_stone = Vision("dailies\\blue_stone.png")
search_for_a_kh = Vision("dailies\\search_for_a_kh.png")
participate = Vision("dailies\\participate.png")
daily_complete = Vision("dailies\\daily_complete.png")
daily_tasks_complete = Vision("dailies\\daily_tasks_complete.png")
# Daily boss fight
boss_battle = Vision("dailies\\boss_battle.png")
normal_diff_boss_battle = Vision("dailies\\normal_difficulty.png")
plus_auto_ticket = Vision("dailies\\plus_auto_ticket.png")
# Patrol
claim_reward = Vision("dailies\\claim_reward.png")
complete_all = Vision("dailies\\complete_all.png")
reward = Vision("dailies\\patrol_reward.png", image_name="reward")
set_all_patrol = Vision("dailies\\set_all.png")
patrol_all = Vision("dailies\\patrol_all.png")
patrol_dispatched = Vision("dailies\\patrol_dispatched.png")
# Fort Solgress
fort_solgress_special = Vision("dailies\\fs_special.png")
fs_event_dungeon = Vision("dailies\\event_dungeon.png")
fs_special_6th_floor = Vision("dailies\\6th_floor.png")
not_enough_dungeon_keys = Vision("dailies\\not_enough_dungeon_keys.png")
event_special_fs_dungeon = Vision("dailies\\event_special_fs_dungeon.png")
event_special_fs_battle = Vision("dailies\\event_special_fs_battle.png")
ad_wheel_free = Vision("dailies\\ad_wheel_free.png")
ad_wheel_play = Vision("dailies\\ad_wheel_play.png")
# Friendship coins
send_friendship_coins = Vision("dailies\\send_friendship_coins.png")
claim_all = Vision("dailies\\claim_all.png")
exit_cross = Vision("dailies\\exit_cross.png")
# Vanya ale
meli_affection = Vision("dailies\\meli_affection.png")
perci_affection = Vision("dailies\\perci_affection.png")
# Brawl
brawl = MultiVision("dailies\\brawl.png", "dailies\\brawl_new.png", image_name="brawl")
receive_brawl = Vision("dailies\\receive_brawl.png")
receive_brawl_extended = Vision("dailies\\receive_brawl_extended.png")
view_pvp_results = Vision("dailies\\view_results.png")
join_all = Vision("dailies\\join_all.png")
ready_up_brawl = Vision("dailies\\ready_up_brawl.png")
battle_brawl = Vision("dailies\\battle_brawl.png")
# PVP
search_pvp_match = Vision("dailies\\search_pvp_match.png")
tier_up_failed = Vision("dailies\\tier_up_failed.png")
tier_up_successful = Vision("dailies\\tier_up_successful.png")
# Whales
membership_perk = Vision("dailies\\membership_perk.png")

# For weeklies
kh_boss_battle = Vision("weeklies\\kh_boss_battle.png")

# Boss Battles
sim_clear_on = Vision("boss_battle\\sim_clear_on.png")
activate_all_on = Vision("boss_battle\\activate_all_on.png")
boss_one_star = Vision("boss_battle\\boss_one_star.png")
stage_melee_of_phantasms = Vision("boss_battle\\stage_melee_of_phantasms.png")
death_match_vanya = Vision("boss_battle\\death_match_vanya.png")
boss_battle_loading_screen = Vision("boss_battle\\boss_battle_loading_screen.png")

# Create a single OkVision instance for all OK buttons
ok_main_button = MultiVision(
    "ok_buttons\\ok_button.jpg",
    "ok_buttons\\OK_save_party.png",
    "ok_buttons\\ok_bird_defeat.png",
    "ok_buttons\\fb_ok_button.png",
    "ok_buttons\\ok_pvp_defeat.png",
    "ok_buttons\\salvage_ok.png",
    "ok_buttons\\bird_okay.png",
    "ok_buttons\\finished_fight_ok.png",
    "ok_buttons\\forfeit_fight_ok.png",
    "ok_buttons\\demon_ok.jpg",
    "ok_buttons\\dead_ok.jpg",
    "ok_buttons\\kicked_ok.png",
    "ok_buttons\\ok_maintenance.png",
    image_name="Ok button",
)

# For Supreme Deity Battle
supreme_deity_menu = Vision("supreme_deity\\supreme_deity_menu.png")  # Supreme Deity Battle, Weekly tab of the Battle menu
sd_menu_title = Vision("supreme_deity\\sd_menu_title.png")
sd_hard = Vision("supreme_deity\\sd_hard.png")
sd_extreme = Vision("supreme_deity\\sd_extreme.png")
sd_hell = Vision("supreme_deity\\sd_hell.png")
sd_register_all = Vision("supreme_deity\\sd_register_all.png")  # Coin screen of a locked difficulty (Register All)
sd_coin_settings_gear = Vision("supreme_deity\\sd_coin_settings_gear.png")  # Gear next to Register All
sd_coin_settings_title = Vision("supreme_deity\\sd_coin_settings_title.png")  # "Bulk Selection Settings" popup
sd_coin_settings_apply = Vision("supreme_deity\\sd_coin_settings_apply.png")  # Green Apply of that popup
# Banners shown when a phase starts
sd_banner_first = Vision("supreme_deity\\sd_banner_first.png")  # "First Judgment"
sd_banner_second = Vision("supreme_deity\\sd_banner_second.png")  # "Second Judgment"
sd_banner_third = Vision("supreme_deity\\sd_banner_third.png")  # "Third Judgment"
sd_banner_fourth = Vision("supreme_deity\\sd_banner_fourth.png")  # "Fourth Judgment"
sd_new_messengers = Vision("supreme_deity\\sd_new_messengers.png")  # "New Supreme Deity's Messengers have been sent."
sd_vs = Vision("supreme_deity\\sd_vs.png")  # Before the Forces of Protection and the final boss
sd_enemy_turn = Vision("supreme_deity\\sd_enemy_turn.png")  # "ENEMY TURN", once our cards are played
sd_stigmata_menu_weakening = Vision("supreme_deity\\sd_stigmata_menu_weakening.png")  # Only matches when available
sd_stigmata_menu_destruction = Vision("supreme_deity\\sd_stigmata_menu_destruction.png")
sd_stigmata_menu_reinforcement = Vision("supreme_deity\\sd_stigmata_menu_reinforcement.png")  # "Strengthening" rune
sd_stigmata_menu_purification = Vision("supreme_deity\\sd_stigmata_menu_purification.png")  # "Healing" rune
sd_stigmata_menu_close = Vision("supreme_deity\\sd_stigmata_menu_close.png")
sd_final_boss = Vision("supreme_deity\\sd_final_boss.png")  # Frame of the final boss portrait (Sariel, Ludociel...)
sd_talent_odin = Vision("supreme_deity\\sd_talent_odin.png")  # Omnipotence
# Targeting verification captures: the focused enemy is captured in its deselected and selected
# forms, one pair per focused phase. After the focus click, the selected form must appear near the
# clicked enemy's position
sd_phase_2_deselected = Vision("supreme_deity\\phase_2_turn_1_deselected.png")
sd_phase_2_selected = Vision("supreme_deity\\phase_2_turn_1_selected.png")
sd_phase_3_deselected = Vision("supreme_deity\\phase_3_turn_1_deselected.png")
sd_phase_3_selected = Vision("supreme_deity\\phase_3_turn_1_selected.png")# The team's cards: Festival Odin, Gawain, Hel, LoliMerlin
sd_odin_st = Vision("supreme_deity\\sd_odin_st.png")  # Spear of Wrath, removes the stance
sd_odin_aoe = Vision("supreme_deity\\sd_odin_aoe.png")  # Heavenfall
sd_odin_ult = Vision("supreme_deity\\sd_odin_ult.png")  # Ragnarok Break
sd_gawain_st = Vision("supreme_deity\\sd_gawain_st.png")  # Ruthless Violence
sd_gawain_aoe = Vision("supreme_deity\\sd_gawain_aoe.png")  # Golden Cataclysm
sd_gawain_ult = Vision("supreme_deity\\sd_gawain_ult.png")  # Sunshine Burst
sd_hel_1 = Vision("supreme_deity\\sd_hel_1.png")  # Strict Overseer
sd_hel_2 = Vision("supreme_deity\\sd_hel_2.png")  # Scolding Chop
sd_hel_ult = Vision("supreme_deity\\sd_hel_ult.png")  # Soul Slaughter
sd_merlin_st = Vision("supreme_deity\\sd_merlin_st.png")  # Mana Ballista
sd_merlin_aoe = Vision("supreme_deity\\sd_merlin_aoe.png")  # Double Mana Fusion
sd_merlin_ult = Vision("supreme_deity\\sd_merlin_ult.png")  # All Elemental
# The 2nd team's cards (--team aqua): Aqua, Liz, Tristan, Violet. STILL TO CAPTURE
sd_aqua_team_talent = Vision("supreme_deity\\sd_aqua_team_talent.png")
sd_aqua_debuff = Vision("supreme_deity\\sd_aqua_debuff.png")
sd_aqua_ult = Vision("supreme_deity\\sd_aqua_ult.png")
sd_liz_st = Vision("supreme_deity\\sd_liz_st.png")
sd_liz_aoe = Vision("supreme_deity\\sd_liz_aoe.png")
sd_liz_ult = Vision("supreme_deity\\sd_liz_ult.png")
sd_tristan_st = Vision("supreme_deity\\sd_tristan_st.png")
sd_tristan_debuff = Vision("supreme_deity\\sd_tristan_debuff.png")
sd_tristan_ult = Vision("supreme_deity\\sd_tristan_ult.png")
sd_violet_st = Vision("supreme_deity\\sd_violet_st.png")
sd_violet_aoe = Vision("supreme_deity\\sd_violet_aoe.png")
sd_violet_ult = Vision("supreme_deity\\sd_violet_ult.png")
sd_aqua_team_shield = Vision("supreme_deity\\sd_aqua_team_shield.png")
# The Ellatte team's cards (--team ellatte), named after their skills. STILL TO CAPTURE
sd_talent_blooming_sanctuary = Vision("supreme_deity\\sd_talent_blooming_sanctuary.png")
sd_card_healing_mist = Vision("supreme_deity\\sd_card_healing_mist.png")
sd_card_swirling_blade = Vision("supreme_deity\\sd_card_swirling_blade.png")
sd_card_dancing_ray = Vision("supreme_deity\\sd_card_dancing_ray.png")
sd_card_midnight_pirouette = Vision("supreme_deity\\sd_card_midnight_pirouette.png")
sd_card_vorpal_blade = Vision("supreme_deity\\sd_card_vorpal_blade.png")
sd_card_sword_dance = Vision("supreme_deity\\sd_card_sword_dance.png")
sd_card_goddess_rush = Vision("supreme_deity\\sd_card_goddess_rush.png")
sd_card_angel_assault = Vision("supreme_deity\\sd_card_angel_assault.png")
sd_card_divine_judgment = Vision("supreme_deity\\sd_card_divine_judgment.png")
sd_card_multiple_cuts = Vision("supreme_deity\\sd_card_multiple_cuts.png")
sd_card_shining_downpour = Vision("supreme_deity\\sd_card_shining_downpour.png")
sd_card_get_the_bad_guy = Vision("supreme_deity\\sd_card_get_the_bad_guy.png")
# Ellie / new Margaret / Aqua / Ellatte team (Ellie's and Ellatte's cards above). Made from the icon library
sd_card_celestial_blessing = Vision("supreme_deity\\sd_card_celestial_blessing.png")  # Margaret, buff
sd_card_holy_flare = Vision("supreme_deity\\sd_card_holy_flare.png")  # Margaret, single target + damage taken up
sd_card_margaret_ult = Vision("supreme_deity\\sd_card_margaret_ult.png")  # Margaret's ult (unused by the plan)
sd_card_water_attack = Vision("supreme_deity\\sd_card_water_attack.png")  # Aqua, single target
sd_card_area_heal = Vision("supreme_deity\\sd_card_area_heal.png")  # Aqua, heal + cleanse
sd_card_god_requiem = Vision("supreme_deity\\sd_card_god_requiem.png")  # Aqua's ult, 700% AOE
# Ludociel team (red Ludociel)
sd_card_fruits_shower = Vision("supreme_deity\\sd_card_fruits_shower.png")
sd_card_memory_of_summer = Vision("supreme_deity\\sd_card_memory_of_summer.png")
sd_card_ludociel_ult = Vision("supreme_deity\\sd_card_ludociel_ult.png")
# Phase 3 enemy info panel: the Supreme Deity's Favor icon and its stack number
sd_favor_icon = Vision("supreme_deity\\sd_favor_icon.png")
sd_favor_digit_2 = Vision("supreme_deity\\sd_favor_digit_2.png")
sd_favor_digit_3 = Vision("supreme_deity\\sd_favor_digit_3.png")
sd_favor_digit_4 = Vision("supreme_deity\\sd_favor_digit_4.png")

# Surtr & the Primordial Flame (Hall of Genesis floors 1-3).
# Team: Joker (Sabunak), Queen (Salos), Violet (Roxy), The Other Ban (Tarmiel). Violet's ult reuses sd_card_sword_dance.
surtr = Vision("surtr\\surtr.png")  # Surtr on the Demonic Beast selection screen
surtr_stance = Vision("surtr\\surtr_stance.png")  # Surtr's stance icon: orange square, white return arrow
surtr_joker_slash = Vision("surtr\\joker_slash.png")
surtr_joker_aoe = Vision("surtr\\joker_aoe.png")
surtr_joker_ult = Vision("surtr\\joker_ult.png")
surtr_queen_purple = Vision("surtr\\queen_purple.png")
surtr_queen_drift_blow = Vision("surtr\\queen_drift_blow.png")
surtr_queen_ult = Vision("surtr\\queen_ult.png")
surtr_violet_midnight_pirouette = Vision("surtr\\violet_midnight_pirouette.png")
surtr_violet_vorpal_blade = Vision("surtr\\violet_vorpal_blade.png")  # Infection on all enemies
surtr_ban_captivating_beauty = Vision("surtr\\ban_captivating_beauty.png")  # Mark of Craving, +150% damage
surtr_ban_red = Vision("surtr\\ban_red.png")
surtr_ban_ult = Vision("surtr\\ban_ult.png")
surtr_joker_talent = Vision("surtr\\joker_talent.png")  # Joker's talent button, ready to use
# Floor 3 phase 3: an action slot shown as a green card ("play a heal here"; any card is accepted without one)
surtr_heal_slot = Vision("surtr\\heal_slot.png")
# Floor 3 phase 3: an orange action slot (any card) and a red one with a sword (an attack card)
surtr_any_slot = Vision("surtr\\any_slot.png")
surtr_attack_slot = Vision("surtr\\attack_slot.png")
# ... and blue (a buff), purple with skulls (a debuff), gold (a stance)
surtr_buff_slot = Vision("surtr\\buff_slot.png")
surtr_debuff_slot = Vision("surtr\\debuff_slot.png")
surtr_stance_slot = Vision("surtr\\stance_slot.png")

# Event boss Kimara (Joker / Violet / Ban / LR Shin). Joker's and Violet's cards reuse the Surtr pictures.
# Shin (disaster_shin) and Ban (ban_perfect) come from 7DS_icon_library; kimara\\video\\ are backups cut from a clear video
kimara_shin_volley_fire = Vision("kimara\\shin_volley_fire.png")  # AoE + debuff (-40% damage dealt)
kimara_shin_concentrated_fire = Vision("kimara\\shin_concentrated_fire.png")  # Raid AoE, 3x on debuffed
kimara_shin_ult = Vision("kimara\\shin_ult.png")
kimara_ban_dangerous_block = Vision("kimara\\ban_dangerous_block.png")  # Ablation, 3x on debuffed
kimara_ban_pink = Vision("kimara\\ban_pink.png")  # Ban's other card (not in the plan)
kimara_ban_ult = Vision("kimara\\ban_ult.png")
kimara_shin_volley_fire_video = Vision("kimara\\video\\shin_volley_fire.png")
kimara_shin_concentrated_fire_video = Vision("kimara\\video\\shin_concentrated_fire.png")
kimara_ban_dangerous_block_video = Vision("kimara\\video\\ban_dangerous_block.png")
kimara_ban_pink_video = Vision("kimara\\video\\ban_pink.png")
kimara_pink_card = Vision("kimara\\pink_card.png")  # older name, kept for compatibility

# Mael/Escanor (Surtr --team escanor)
sd_card_heavenly_retribution = Vision("supreme_deity\\sd_card_heavenly_retribution.png")  # Mael form, single target
sd_card_brilliant_judgement = Vision("supreme_deity\\sd_card_brilliant_judgement.png")  # Mael form, AOE
sd_card_divine_sword = Vision("supreme_deity\\sd_card_divine_sword.png")  # Escanor form, single target
sd_card_divine_mace = Vision("supreme_deity\\sd_card_divine_mace.png")  # Escanor form, AOE
sd_talent_descent_sun = Vision("supreme_deity\\sd_talent_descent_sun.png")  # Mael form's talent (red, ready)
sd_talent_descent_light = Vision("supreme_deity\\sd_talent_descent_light.png")  # Escanor form's talent (blue, ready)
sd_card_mael_ult = Vision("supreme_deity\\sd_card_mael_ult.png")  # Mael/Escanor's ult, 700% AOE
