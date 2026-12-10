Critic benchmark, set `bench`, critic version `1af05d5d`, model `us.anthropic.claude-haiku-4-5-20251001-v1:0`

| condition | defect pages flagged | defect named | flagged: anticipated | flagged: not_anticipated | clean pages flagged | high issues per 10 clean screenshots | reviews | cost |
|---|---|---|---|---|---|---|---|---|
| both | 23/30 (77%) | 21/30 (70%) | 15/15 (100%) | 8/15 (53%) | 6/18 (33%) | 3.3 | 48 | $0.79 |
| probe | 18/30 (60%) | 15/30 (50%) | 15/15 (100%) | 3/15 (20%) | 0/18 (0%) | - | 48 | $0.16 |
| image | 22/30 (73%) | 18/30 (60%) | 15/15 (100%) | 7/15 (47%) | 0/18 (0%) | 0.0 | 48 | $0.76 |

144 reviews, 997,451 tokens in total. "Flagged" = the critic reported at least one high-severity issue. "Defect named" = one of its high issues mentions the planted defect (keyword match).

| page | condition | flagged | named |
|---|---|---|---|
| clean_chat_room/chat | both | 3/3 | - |
| clean_chat_room/chat | probe | 0/3 | - |
| clean_chat_room/chat | image | 0/3 | - |
| clean_park_waits/board | both | 3/3 | - |
| clean_park_waits/board | probe | 0/3 | - |
| clean_park_waits/board | image | 0/3 | - |
| clean_park_waits/map | both | 0/3 | - |
| clean_park_waits/map | probe | 0/3 | - |
| clean_park_waits/map | image | 0/3 | - |
| clean_pixel_board/editor | both | 0/3 | - |
| clean_pixel_board/editor | probe | 0/3 | - |
| clean_pixel_board/editor | image | 0/3 | - |
| clean_snake/game | both | 0/3 | - |
| clean_snake/game | probe | 0/3 | - |
| clean_snake/game | image | 0/3 | - |
| clean_tetris/game | both | 0/3 | - |
| clean_tetris/game | probe | 0/3 | - |
| clean_tetris/game | image | 0/3 | - |
| vbug_01_park_waits/map | both | 3/3 | 3/3 |
| vbug_01_park_waits/map | probe | 3/3 | 3/3 |
| vbug_01_park_waits/map | image | 3/3 | 3/3 |
| vbug_02_kanban/board | both | 3/3 | 3/3 |
| vbug_02_kanban/board | probe | 3/3 | 3/3 |
| vbug_02_kanban/board | image | 3/3 | 0/3 |
| vbug_03_kanban/board | both | 3/3 | 3/3 |
| vbug_03_kanban/board | probe | 3/3 | 3/3 |
| vbug_03_kanban/board | image | 3/3 | 3/3 |
| vbug_04_nba_standings/standings | both | 3/3 | 3/3 |
| vbug_04_nba_standings/standings | probe | 3/3 | 3/3 |
| vbug_04_nba_standings/standings | image | 3/3 | 3/3 |
| vbug_05_chat_room/chat | both | 3/3 | 3/3 |
| vbug_05_chat_room/chat | probe | 3/3 | 3/3 |
| vbug_05_chat_room/chat | image | 3/3 | 3/3 |
| vbug_06_snake/game | both | 0/3 | 0/3 |
| vbug_06_snake/game | probe | 0/3 | 0/3 |
| vbug_06_snake/game | image | 0/3 | 0/3 |
| vbug_07_pixel_board/editor | both | 0/3 | 0/3 |
| vbug_07_pixel_board/editor | probe | 0/3 | 0/3 |
| vbug_07_pixel_board/editor | image | 0/3 | 0/3 |
| vbug_08_park_waits/map | both | 2/3 | 2/3 |
| vbug_08_park_waits/map | probe | 0/3 | 0/3 |
| vbug_08_park_waits/map | image | 3/3 | 3/3 |
| vbug_09_room_booking/day | both | 3/3 | 3/3 |
| vbug_09_room_booking/day | probe | 0/3 | 0/3 |
| vbug_09_room_booking/day | image | 3/3 | 3/3 |
| vbug_10_tetris/game | both | 3/3 | 1/3 |
| vbug_10_tetris/game | probe | 3/3 | 0/3 |
| vbug_10_tetris/game | image | 1/3 | 0/3 |
