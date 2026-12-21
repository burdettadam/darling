/*
This file is part of Darling.

Copyright (C) 2026 Lubos Dolezel

Darling is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

Darling is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with Darling.  If not, see <http://www.gnu.org/licenses/>.
*/

#pragma once

extern "C" {
#include <libavutil/opt.h>
#include <libswresample/swresample.h>
}
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

// The caller has already mapped the channels. Use identical input/output
// layouts so swresample only changes the rate, never the mix or packing.
class __attribute__((visibility("hidden"))) FFmpegPCMResampler
{
public:
	FFmpegPCMResampler() = default;
	FFmpegPCMResampler(const FFmpegPCMResampler&) = delete;
	FFmpegPCMResampler& operator=(const FFmpegPCMResampler&) = delete;
	~FFmpegPCMResampler()
	{
		if (m_context)
			swr_free(&m_context);
	}

	bool start(double from, double to, unsigned channels, unsigned lobes, int beta)
	{
		// Keep fractional, unusual and multichannel formats on the portable path.
		if (channels < 1 || channels > 2 || !(from >= 8000 && from <= 192000)
			|| !(to >= 8000 && to <= 192000) || from != std::floor(from) || to != std::floor(to))
			return false;

		m_context = swr_alloc();
		if (!m_context)
			return false;
		const char* layout = channels == 1 ? "mono" : "stereo";
#if LIBAVUTIL_VERSION_MAJOR >= 59
		const char* inputLayout = "in_chlayout";
		const char* outputLayout = "out_chlayout";
#else
		const char* inputLayout = "in_channel_layout";
		const char* outputLayout = "out_channel_layout";
#endif
		if (av_opt_set(m_context, inputLayout, layout, 0) < 0
			|| av_opt_set(m_context, outputLayout, layout, 0) < 0
			|| av_opt_set_int(m_context, "in_sample_rate", int(from), 0) < 0
			|| av_opt_set_int(m_context, "out_sample_rate", int(to), 0) < 0
			|| av_opt_set_int(m_context, "in_sample_fmt", AV_SAMPLE_FMT_DBLP, 0) < 0
			|| av_opt_set_int(m_context, "out_sample_fmt", AV_SAMPLE_FMT_DBLP, 0) < 0
			|| av_opt_set_int(m_context, "filter_size", 2 * lobes, 0) < 0
			|| av_opt_set_int(m_context, "kaiser_beta", beta, 0) < 0
			|| swr_init(m_context) < 0)
		{
			swr_free(&m_context);
			return false;
		}
		// Enough silence to initialize the filter even for a one-frame clip.
		m_padding = int(std::ceil((2 * lobes + 8) * std::max(1.0, from / to)));
		return true;
	}

	bool active() const { return m_context != nullptr; }

	// Empty input between callbacks must not signal EOF. On EOF pad once,
	// excluding that padding from the caller's rounded output frame budget.
	int convert(std::vector<std::vector<double>>& input, std::vector<std::vector<double>>& output,
		unsigned limit, bool flushing)
	{
		if (flushing && !m_padded)
		{
			for (auto& channel : input)
				channel.resize(channel.size() + m_padding, 0.0);
			m_padded = true;
		}
		const uint8_t* src[2] = {};
		uint8_t* dst[2] = {};
		const double silence = 0;
		for (size_t c = 0; c < input.size(); ++c)
		{
			output[c].resize(limit);
			src[c] = reinterpret_cast<const uint8_t*>(input[c].empty() ? &silence : input[c].data());
			dst[c] = reinterpret_cast<uint8_t*>(output[c].data());
		}
		const int n = swr_convert(m_context, dst, int(limit), src, int(input[0].size()));
		for (auto& channel : input)
			channel.clear();
		return n;
	}

private:
	SwrContext* m_context = nullptr;
	int m_padding = 0;
	bool m_padded = false;
};
