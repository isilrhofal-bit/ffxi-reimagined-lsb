/************************************************************************
 * Guild Shop Persistence Module: the parts without a database
 *
 * The write queue and the retry rule of guild_shop_persistence.cpp, kept
 * apart from the database and Lua so they can be unit tested
 * (src/test/tests/local_persistence_modules_tests.cpp).
 *
 * Ported from Phoenix (https://github.com/phoenixffxi/Phoenix, commit
 * bad97fd681, modules/phoenix/cpp/guild_shop_persistence.cpp) by Kipling
 * and Frankie-hz. GPL-3.0, the same as this project.
 ************************************************************************/

#pragma once

#include "common/cbasetypes.h"

#include <algorithm>
#include <cstddef>
#include <map>
#include <string>
#include <utility>
#include <vector>

namespace guildShopPersistence
{

// One row of guild_shop_state.
struct ShopRow
{
    std::string shop;
    uint16      itemId    = 0;
    uint16      stock     = 0;
    uint32      buyPrice  = 0;
    uint32      sellPrice = 0;
    uint8       offered   = 0;
    uint32      lastRoll  = 0;
};

// Rows waiting to be written, at most one per shop item. A newer row for an
// item replaces the older one: each row carries the item's whole state, so
// only the newest matters, and rows that keep failing to write cannot pile up.
class PendingRows
{
public:
    void add(ShopRow row)
    {
        auto key = std::make_pair(row.shop, row.itemId);
        rows_.insert_or_assign(std::move(key), std::move(row));
    }

    auto empty() const -> bool
    {
        return rows_.empty();
    }

    auto size() const -> std::size_t
    {
        return rows_.size();
    }

    // In (shop, itemId) order.
    auto rows() const -> std::vector<ShopRow>
    {
        std::vector<ShopRow> out;
        out.reserve(rows_.size());
        for (const auto& [key, row] : rows_)
        {
            out.push_back(row);
        }

        return out;
    }

    void clear()
    {
        rows_.clear();
    }

private:
    std::map<std::pair<std::string, uint16>, ShopRow> rows_;
};

// When to try a failing write again, and when to stop.
// After the n-th failed write in a row, the next 2^(n-1) ticks are skipped,
// at most kMaxWaitTicks. The kMaxFailures-th failure in a row ends the writes.
// With the 2.4 second time-server tick that is 127 skipped ticks, about five
// minutes, before persistence gives up.
class WriteBackoff
{
public:
    static constexpr uint32 kMaxFailures  = 8;
    static constexpr uint32 kMaxWaitTicks = 64;

    // Called once per tick that has rows to write. False while waiting after a failure.
    auto shouldAttempt() -> bool
    {
        if (waitTicks_ > 0)
        {
            --waitTicks_;
            return false;
        }

        return true;
    }

    void onSuccess()
    {
        failures_  = 0;
        waitTicks_ = 0;
    }

    // True when this failure is the kMaxFailures-th in a row: stop writing.
    auto onFailure() -> bool
    {
        ++failures_;
        if (failures_ >= kMaxFailures)
        {
            return true;
        }

        waitTicks_ = std::min(uint32{ 1 } << (failures_ - 1), kMaxWaitTicks);
        return false;
    }

    auto failures() const -> uint32
    {
        return failures_;
    }

    auto waitTicks() const -> uint32
    {
        return waitTicks_;
    }

private:
    uint32 failures_  = 0;
    uint32 waitTicks_ = 0;
};

} // namespace guildShopPersistence
