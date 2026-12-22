package main

import (
	"math"
	"math/cmplx"
	"time"
)

const (
	numBands = 16
	// The bands' edges, spaced evenly in octaves between these.
	lowHz  = 40.0
	highHz = 16000.0
	// The scale: a band at the top reads 255, one floorDB under it 0. The top follows the loudest band: up at once,
	// down slowly, so a quiet record still fills the display (as the Pico does for L and R).
	floorDB     = 48.0
	headroomDB  = 3.0
	topFallDBps = 3.0
	lowestTopDB = -60.0
	// Music has less energy the higher it goes, about 3 dB an octave: the bands are tilted by as much, about 1 kHz,
	// so the treble does not sit at the bottom.
	tiltDBperOct = 3.0
)

// analyser turns a chunk of mono samples into the 16 bands, 0..255.
type analyser struct {
	n      int
	window []float64
	lo, hi [numBands]int     // each band's bins, lo..hi-1
	tilt   [numBands]float64 // dB added to each band
	norm   float64           // dB: a full-scale sine reads 0
	top    float64
	topAt  time.Time
	spec   []complex128
}

func newAnalyser(n int, rate float64) *analyser {
	a := &analyser{n: n, window: make([]float64, n), spec: make([]complex128, n), top: lowestTopDB}
	sum := 0.0
	for i := range a.window {
		a.window[i] = 0.5 - 0.5*math.Cos(2*math.Pi*float64(i)/float64(n))
		sum += a.window[i]
	}
	a.norm = -20 * math.Log10(sum/2)
	binHz := rate / float64(n)
	prev := 1
	for b := 0; b < numBands; b++ {
		edge := lowHz * math.Pow(highHz/lowHz, float64(b+1)/numBands)
		hi := int(math.Round(edge / binHz))
		if hi <= prev {
			hi = prev + 1
		}
		if hi > n/2 {
			hi = n / 2
		}
		a.lo[b], a.hi[b] = prev, hi
		prev = hi
		centre := lowHz * math.Pow(highHz/lowHz, (float64(b)+0.5)/numBands)
		a.tilt[b] = tiltDBperOct * math.Log2(centre/1000)
	}
	return a
}

// bands measures one chunk. Each band is the strongest bin in it (as a needle on that band would read a tone),
// tilted, then placed on the scale.
func (a *analyser) bands(samples []float64, now time.Time) [numBands]byte {
	for i, s := range samples {
		a.spec[i] = complex(s*a.window[i], 0)
	}
	fft(a.spec)
	var db [numBands]float64
	loudest := math.Inf(-1)
	for b := 0; b < numBands; b++ {
		peak := 0.0
		for k := a.lo[b]; k < a.hi[b]; k++ {
			if m := cmplx.Abs(a.spec[k]); m > peak {
				peak = m
			}
		}
		db[b] = math.Inf(-1)
		if peak > 0 {
			db[b] = 20*math.Log10(peak) + a.norm + a.tilt[b]
		}
		loudest = math.Max(loudest, db[b])
	}
	a.follow(loudest+headroomDB, now)
	var out [numBands]byte
	for b, d := range db {
		v := (d - (a.top - floorDB)) / floorDB * 255
		out[b] = byte(math.Max(0, math.Min(255, math.Round(v))))
	}
	return out
}

// follow moves the scale's top: up at once to want, down topFallDBps a second, never under lowestTopDB.
func (a *analyser) follow(want float64, now time.Time) {
	if !a.topAt.IsZero() {
		a.top -= topFallDBps * now.Sub(a.topAt).Seconds()
	}
	a.topAt = now
	if want > a.top {
		a.top = want
	}
	if a.top < lowestTopDB {
		a.top = lowestTopDB
	}
}

// fft transforms x in place; len(x) is a power of two.
func fft(x []complex128) {
	n := len(x)
	for i, j := 1, 0; i < n; i++ {
		bit := n >> 1
		for ; j&bit != 0; bit >>= 1 {
			j ^= bit
		}
		j ^= bit
		if i < j {
			x[i], x[j] = x[j], x[i]
		}
	}
	for size := 2; size <= n; size <<= 1 {
		step := cmplx.Exp(complex(0, -2*math.Pi/float64(size)))
		for start := 0; start < n; start += size {
			w := complex(1, 0)
			for k := 0; k < size/2; k++ {
				u, v := x[start+k], x[start+k+size/2]*w
				x[start+k], x[start+k+size/2] = u+v, u-v
				w *= step
			}
		}
	}
}
