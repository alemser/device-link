package main

import (
	"math"
	"math/cmplx"
	"testing"
	"time"
)

const rate = 44100.0

func tone(n int, hz, amp float64) []float64 {
	s := make([]float64, n)
	for i := range s {
		s[i] = amp * math.Sin(2*math.Pi*hz*float64(i)/rate)
	}
	return s
}

// bandOf is the band holding the bin nearest hz.
func bandOf(a *analyser, hz float64) int {
	k := int(math.Round(hz / (rate / 2048)))
	for b := 0; b < numBands; b++ {
		if k >= a.lo[b] && k < a.hi[b] {
			return b
		}
	}
	return -1
}

func TestFFT(t *testing.T) {
	x := make([]complex128, 16)
	x[1] = 1
	fft(x)
	for k, v := range x {
		want := cmplx.Exp(complex(0, -2*math.Pi*float64(k)/16))
		if cmplx.Abs(v-want) > 1e-9 {
			t.Fatalf("bin %d: %v, want %v", k, v, want)
		}
	}
}

func TestEdges(t *testing.T) {
	a := newAnalyser(2048, rate)
	if a.lo[0] < 1 || a.hi[numBands-1] > 1024 {
		t.Fatalf("outside the spectrum: %d..%d", a.lo[0], a.hi[numBands-1])
	}
	for b := 0; b < numBands; b++ {
		if a.hi[b] <= a.lo[b] || (b > 0 && a.lo[b] != a.hi[b-1]) {
			t.Fatalf("band %d: %d..%d", b, a.lo[b], a.hi[b])
		}
	}
}

// A tone lights its own band at the top and leaves the far ones at the bottom, wherever it is.
func TestToneLightsItsBand(t *testing.T) {
	for _, hz := range []float64{60, 250, 1000, 4000, 12000} {
		a := newAnalyser(2048, rate)
		got := a.bands(tone(2048, hz, 0.5), time.Unix(0, 0))
		want := bandOf(a, hz)
		best := 0
		for b := range got {
			if got[b] > got[best] {
				best = b
			}
		}
		if best != want || got[best] < 230 {
			t.Errorf("%v Hz: band %d at %d, want band %d near the top; %v", hz, best, got[best], want, got)
		}
		if far := (want + 8) % numBands; got[far] > 20 {
			t.Errorf("%v Hz: band %d at %d", hz, far, got[far])
		}
	}
}

// The scale follows the music: a quieter tone reads the same once the top has come down, and the top falls slowly.
func TestScaleFollows(t *testing.T) {
	a := newAnalyser(2048, rate)
	t0 := time.Unix(0, 0)
	k := bandOf(a, 1000)
	loud := a.bands(tone(2048, 1000, 0.5), t0)
	top := a.top
	quiet := a.bands(tone(2048, 1000, 0.05), t0.Add(time.Second))
	if math.Abs(a.top-(top-topFallDBps)) > 0.01 {
		t.Fatalf("top %v after 1 s, want %v", a.top, top-topFallDBps)
	}
	if quiet[k] >= loud[k] {
		t.Fatalf("20 dB down reads %d, loud %d", quiet[k], loud[k])
	}
	var late [numBands]byte
	for s := 2; s < 20; s++ {
		late = a.bands(tone(2048, 1000, 0.05), t0.Add(time.Duration(s)*time.Second))
	}
	if late[k] < loud[k]-5 {
		t.Fatalf("after 20 s the quiet tone reads %d, the loud one did %d", late[k], loud[k])
	}
	silence := a.bands(make([]float64, 2048), t0.Add(time.Hour))
	if a.top != lowestTopDB || silence != ([numBands]byte{}) {
		t.Fatalf("silence: top %v, %v", a.top, silence)
	}
}
