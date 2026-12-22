package main

import (
	"encoding/binary"
	"math"
	"net"
	"os"
	"path/filepath"
	"testing"
	"time"
)

func vuFrame(l, r float32) []byte {
	f := make([]byte, vuFrameSize)
	binary.LittleEndian.PutUint32(f[0:], math.Float32bits(l))
	binary.LittleEndian.PutUint32(f[4:], math.Float32bits(r))
	binary.LittleEndian.PutUint64(f[8:], 12345)
	return f
}

func TestPacket(t *testing.T) {
	var b [numBands]byte
	for i := range b {
		b[i] = byte(i * 16)
	}
	p := packet(vuFrame(0.25, 0.5), flagMusic|flagGateKnown, b, true)
	if len(p) != 28 || string(p[:2]) != "MV" || p[2] != 1 || p[3] != flagMusic|flagGateKnown|flagBands {
		t.Fatalf("head % x", p[:4])
	}
	if l := math.Float32frombits(binary.LittleEndian.Uint32(p[4:])); l != 0.25 {
		t.Fatalf("L %v", l)
	}
	if r := math.Float32frombits(binary.LittleEndian.Uint32(p[8:])); r != 0.5 {
		t.Fatalf("R %v", r)
	}
	if p[12] != 0 || p[27] != 240 {
		t.Fatalf("bands % x", p[12:])
	}
	p = packet(vuFrame(0.25, 0.5), 0, b, false)
	if p[3] != 0 || p[27] != 0 {
		t.Fatalf("stale bands sent: flags %d, % x", p[3], p[12:])
	}
}

func TestSubscriptions(t *testing.T) {
	r := newRelay()
	now := time.Unix(1000, 0)
	for i := 0; i < maxSubs; i++ {
		if !r.subscribe(&net.UDPAddr{IP: net.IPv4(192, 168, 1, byte(10+i)), Port: 5000}, now) {
			t.Fatal("refused", i)
		}
	}
	if r.subscribe(&net.UDPAddr{IP: net.IPv4(192, 168, 1, 99), Port: 5000}, now) {
		t.Fatal("one too many accepted")
	}
	if !r.anyone(now.Add(leaseTTL)) || r.anyone(now.Add(leaseTTL+time.Millisecond)) {
		t.Fatal("the lease")
	}
	select {
	case <-r.wanted:
	default:
		t.Fatal("the PCM reader not woken")
	}
}

func TestBandsFresh(t *testing.T) {
	r := newRelay()
	now := time.Unix(1000, 0)
	if _, ok := r.currentBands(now); ok {
		t.Fatal("bands before any PCM")
	}
	r.setBands([numBands]byte{1}, now)
	if _, ok := r.currentBands(now.Add(bandsFresh - time.Millisecond)); !ok {
		t.Fatal("fresh bands refused")
	}
	if _, ok := r.currentBands(now.Add(bandsFresh)); ok {
		t.Fatal("stale bands sent")
	}
}

func TestGate(t *testing.T) {
	dir := t.TempDir()
	p := filepath.Join(dir, "gate.json")
	for _, c := range []struct {
		body      string
		music, ok bool
	}{
		{`{"state":"programme"}`, true, true},
		{`{"state":"idle"}`, false, true},
		{`{"state":"idle","playback_source":"airplay"}`, true, true},
		{`{"state":"idle","playback_source":"bluetooth"}`, true, true},
		{`{"state":"warming"}`, false, false},
		{`not json`, false, false},
	} {
		os.WriteFile(p, []byte(c.body), 0o644)
		if music, ok := readGate(p); music != c.music || ok != c.ok {
			t.Errorf("%s: music %v ok %v", c.body, music, ok)
		}
	}
	if _, ok := readGate(filepath.Join(dir, "none")); ok {
		t.Error("a missing gate read")
	}
}
