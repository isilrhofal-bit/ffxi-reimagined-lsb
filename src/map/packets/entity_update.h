/*
===========================================================================

  Copyright (c) 2010-2015 Darkstar Dev Teams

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

#include "basic.h"

enum MODELTYPE
{
    MODEL_STANDARD  = 0,
    MODEL_EQUIPPED  = 1,
    MODEL_DOOR      = 2,
    MODEL_ELEVATOR  = 3,
    MODEL_SHIP      = 4,
    MODEL_UNK_5     = 5,
    MODEL_AUTOMATON = 6,
    MODEL_CHOCOBO   = 7,
};

class CBaseEntity;

class CEntityUpdatePacket : public CBasicPacket
{
public:
    CEntityUpdatePacket(CBaseEntity* PEntity, ENTITYUPDATE type, uint8 updatemask);

    // Merges a later update for the same entity into this packet while it waits in the send
    // queue (CCharEntity::updateEntityPacket). A spawn stays a spawn: an update merged into it
    // rebuilds the packet as a spawn from the entity's current state, with the bits of every update
    // merged since the spawn, because the spawn layout is the only one that carries a renamed
    // entity's gear and long name together. A spawn merged into a pending update replaces it.
    void updateWith(CBaseEntity* PEntity, ENTITYUPDATE type, uint8 updatemask);

private:
    void clear(const CBaseEntity* PEntity);

    bool  isSpawn_{ false };      // this packet is a spawn, and no despawn has been merged into it since
    uint8 mergedUpdateMask_{ 0 }; // the update bits merged into this packet since its last spawn or despawn
};
