# Data Levels Context

The official free WebSocket gives excellent high-level market state, but it is not the
same as historical L4.

## L2 vs L3 vs L4

![L2 vs L3 vs L4](assets/l2_l3_l4_explained_clean.png)

## Time, Transitions, Queue

![Time, transition, and queue](assets/time_queue_explained_clean.png)

## L4 Event Streams

![L4 event streams](assets/l4_event_streams_explained_clean.png)

## Practical Translation

| Data | Official public WebSocket? | Agent-feed use | Limitation |
|---|---:|---|---|
| `allMids` | yes | all-market price board | mids only |
| `l2Book` | yes | spread/depth/imbalance | aggregate top-20 levels, no order owners |
| `bbo` | yes | cheap top-of-book health | top of book only |
| `trades` | yes | tape and rolling flow | not resting book state |
| wallet streams | yes, for one wallet | positions, orders, fills, account events | only configured wallet |
| global L3/L4 | no | not available from official public WS | needs node/vendor L4 |

For an agent, L2 + trades + wallet state is usually enough for situational awareness.
For exact queue/wallet behavior across all market makers, you need L4 snapshots/diffs
from a node setup or paid L4 vendor.
