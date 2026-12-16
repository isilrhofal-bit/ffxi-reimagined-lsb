/*
===========================================================================

  Copyright (c) 2026 LandSandBoat Dev Teams

  This program is free software: you can redistribute it and/or modify
  it under the terms of the GNU General Public License as published by
  the Free Software Foundation, either version 3 of the License, or
  (at your option) any later version.

  This program is distributed in the hope that it will be useful,
  but WITHOUT ANY WARRANTY; without even the implied warranty of
  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  GNU General Public License for more details.

  You should have received a copy of the GNU General Public License
  along with this program.  If not, see http://www.gnu.org/licenses/

===========================================================================
*/

#pragma once

#include "common/cbasetypes.h"
#include "data/enums/zone.h"
#include "entities/entity_id.h"
#include "party.h"

#include <vector>

class CBaseEntity;
class CCharEntity;

// Open Mog House state for a character, both as the host and as a visitor
// Why the Mog House closes: the owner's c2s 0x0CB Close, or any zone-out.
enum class MogHouseClose : uint8_t
{
    Request,
    ZoneOut,
};

// A character's party row flags with PARTY_MOGHOUSE as its house is: set while open, clear while closed, the
// other flags kept. Only the character's own map process knows whether the house is open, so only that process
// decides the bit (MogHouseContainer::syncPartyRow); a row written by another process carries no open state.
constexpr auto mogHousePartyFlags(const uint16 flags, const bool open) -> uint16
{
    return open ? static_cast<uint16>(flags | PARTY_MOGHOUSE) : static_cast<uint16>(flags & ~PARTY_MOGHOUSE);
}

class MogHouseContainer
{
public:
    explicit MogHouseContainer(CCharEntity& owner);

    // Host side
    auto isOpen() const -> bool;
    void open();
    void close(MogHouseClose cause);              // also expels visitors
    auto visitors() -> std::vector<CCharEntity*>; // drops visitors who already left
    void addVisitor(CCharEntity* PVisitor);
    // The owner's party row as read at a party reload: writes PARTY_MOGHOUSE when it differs from the house's
    // state (a row inserted by the leader's process when the owner joined from another one) and has the party
    // reloaded again so every member's 0x0DD carries it. true when it wrote.
    auto syncPartyRow(uint16 rowFlags) -> bool;

    // Visitor side
    auto host() const -> CCharEntity*; // owner of the Mog House we're in (self at home), if on this process
    auto visit(uint32 hostId, const CBaseEntity* PNpc) -> bool;
    void expel();
    auto returnZone() const -> xi::ZoneId; // zone of the NPC used to visit

    // Own Mog House in the given zone (Mog Garden "Whence I came"); false if that zone has none
    auto returnHome(xi::ZoneId zoneId) -> bool;

private:
    CCharEntity&          owner_;
    bool                  open_{ false };
    std::vector<EntityId> visitors_;
};
