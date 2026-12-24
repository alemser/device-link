// Command mr780-vu-relay sends the music's levels to the MR 780's Pico over UDP, for the meters on the amp's
// display: left and right, and 16 bands.
//
// It reads what the groove-detector already publishes and changes nothing there (its docs/contracts.md):
//
//   - the VU socket: 16 bytes a frame, ~21.5 a second (float32 L, float32 R, uint64 sample_index);
//   - the gate file: whether music is playing ("state": "programme", or a stream named in "playback_source");
//   - the live PCM socket, only while a Pico asks: 8-byte sample_index + S16_LE stereo. The bands come from it. Not
//     the plain PCM socket: the detector silences that one while AirPlay or Bluetooth plays.
//
// Protocol (UDP port 7092):
//
//	Pico  -> relay  "MRV1"                                      valid for 6 s; the Pico repeats it every 2 s
//	relay -> Pico   "MV" 0x01 flags  float32 L  float32 R  16 x uint8 bands
//	                28 bytes, little-endian; L and R the RMS 0..1; a band 0..255, its level on the relay's scale
//	                flags: bit 0 music playing, bit 1 the gate was read, bit 2 the bands are there
//
// Without a valid request, the relay sends nothing and does not read the PCM.
//
// It also answers "MRS1", the stylus's wear from groove-catalog, on the same port (stylus.go).
package main

import (
	"encoding/binary"
	"encoding/json"
	"flag"
	"io"
	"log"
	"net"
	"os"
	"sync"
	"sync/atomic"
	"time"
)

const (
	vuFrameSize = 16
	packetSize  = 28
	version     = 1
	leaseTTL    = 6 * time.Second
	maxSubs     = 4
	// Bands older than this are not sent: the PCM fell behind or stopped.
	bandsFresh = 300 * time.Millisecond

	flagMusic     = 1 << 0
	flagGateKnown = 1 << 1
	flagBands     = 1 << 2
)

var subscribeMsg = []byte("MRV1")

type relay struct {
	mu   sync.Mutex
	subs map[string]subscriber
	// wanted is signalled when the first subscriber arrives, so the PCM reader can start.
	wanted chan struct{}

	music     atomic.Bool
	gateKnown atomic.Bool

	bandsMu sync.Mutex
	bands   [numBands]byte
	bandsAt time.Time
}

type subscriber struct {
	addr  *net.UDPAddr
	until time.Time
}

func newRelay() *relay {
	return &relay{subs: map[string]subscriber{}, wanted: make(chan struct{}, 1)}
}

// subscribe renews addr's request. Returns false if maxSubs requests are already active.
func (r *relay) subscribe(addr *net.UDPAddr, now time.Time) bool {
	r.mu.Lock()
	defer r.mu.Unlock()
	key := addr.String()
	if _, ok := r.subs[key]; !ok {
		r.expire(now)
		if len(r.subs) >= maxSubs {
			return false
		}
		log.Printf("subscriber %s", key)
	}
	r.subs[key] = subscriber{addr: addr, until: now.Add(leaseTTL)}
	select {
	case r.wanted <- struct{}{}:
	default:
	}
	return true
}

func (r *relay) targets(now time.Time) []*net.UDPAddr {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.expire(now)
	out := make([]*net.UDPAddr, 0, len(r.subs))
	for _, s := range r.subs {
		out = append(out, s.addr)
	}
	return out
}

func (r *relay) anyone(now time.Time) bool {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.expire(now)
	return len(r.subs) > 0
}

func (r *relay) expire(now time.Time) {
	for key, s := range r.subs {
		if now.After(s.until) {
			log.Printf("subscriber %s expired", key)
			delete(r.subs, key)
		}
	}
}

func (r *relay) setBands(b [numBands]byte, now time.Time) {
	r.bandsMu.Lock()
	r.bands, r.bandsAt = b, now
	r.bandsMu.Unlock()
}

func (r *relay) currentBands(now time.Time) ([numBands]byte, bool) {
	r.bandsMu.Lock()
	defer r.bandsMu.Unlock()
	return r.bands, !r.bandsAt.IsZero() && now.Sub(r.bandsAt) < bandsFresh
}

func (r *relay) flags() byte {
	var f byte
	if r.music.Load() {
		f |= flagMusic
	}
	if r.gateKnown.Load() {
		f |= flagGateKnown
	}
	return f
}

// packet builds the datagram for the Pico from a VU frame and the latest bands.
func packet(vu []byte, flags byte, bands [numBands]byte, haveBands bool) []byte {
	p := make([]byte, packetSize)
	p[0], p[1], p[2] = 'M', 'V', version
	copy(p[4:12], vu[0:8]) // L and R already arrive as float32 little-endian
	if haveBands {
		flags |= flagBands
		copy(p[12:], bands[:])
	}
	p[3] = flags
	return p
}

// readGate reads from the detector's gate file whether music is playing: a programme, or a stream (while AirPlay or
// Bluetooth plays the gate stays idle and names the stream in "playback_source", but the VU still follows it).
func readGate(path string) (music, ok bool) {
	data, err := os.ReadFile(path)
	if err != nil {
		return false, false
	}
	var g struct {
		State  string `json:"state"`
		Source string `json:"playback_source"`
	}
	if json.Unmarshal(data, &g) != nil || (g.State != "programme" && g.State != "idle") {
		return false, false
	}
	return g.State == "programme" || g.Source == "airplay" || g.Source == "bluetooth", true
}

func (r *relay) watchGate(path string, every time.Duration) {
	var last time.Time
	for {
		info, err := os.Stat(path)
		switch {
		case err != nil:
			if r.gateKnown.Swap(false) {
				log.Printf("gate %s: %v", path, err)
			}
			r.music.Store(false)
			last = time.Time{}
		case !info.ModTime().Equal(last):
			last = info.ModTime()
			music, ok := readGate(path)
			if ok && music != r.music.Load() {
				log.Printf("gate: music=%v", music)
			}
			r.music.Store(music)
			r.gateKnown.Store(ok)
		}
		time.Sleep(every)
	}
}

func (r *relay) serveSubscriptions(conn *net.UDPConn, st *stylus) {
	buf := make([]byte, 64)
	for {
		n, addr, err := conn.ReadFromUDP(buf)
		if err != nil {
			log.Printf("udp read: %v", err)
			time.Sleep(time.Second)
			continue
		}
		switch string(buf[:n]) {
		case string(subscribeMsg):
			if !r.subscribe(addr, time.Now()) {
				log.Printf("subscriber %s refused: %d already", addr, maxSubs)
			}
		case string(stylusMsg):
			conn.WriteToUDP(st.asked(time.Now()), addr)
		}
	}
}

func (r *relay) pumpVU(sockPath string, conn *net.UDPConn) {
	frame := make([]byte, vuFrameSize)
	for {
		c, err := net.Dial("unix", sockPath)
		if err != nil {
			log.Printf("vu socket: %v (retrying)", err)
			time.Sleep(2 * time.Second)
			continue
		}
		log.Printf("vu socket %s connected", sockPath)
		for {
			if _, err = io.ReadFull(c, frame); err != nil {
				break
			}
			now := time.Now()
			targets := r.targets(now)
			if len(targets) == 0 {
				continue
			}
			bands, fresh := r.currentBands(now)
			p := packet(frame, r.flags(), bands, fresh)
			for _, addr := range targets {
				conn.WriteToUDP(p, addr) // UDP: a lost frame does not matter
			}
		}
		c.Close()
		log.Printf("vu socket closed: %v (reconnecting)", err)
		time.Sleep(time.Second)
	}
}

// pumpBands reads the PCM socket only while someone asks, and turns each chunk into the 16 bands. The detector drops
// chunks for a slow reader and never waits for one, so this cannot hold up capture or recognition.
func (r *relay) pumpBands(sockPath string, chunkFrames int, rate float64) {
	an := newAnalyser(chunkFrames, rate)
	buf := make([]byte, 8+chunkFrames*4)
	mono := make([]float64, chunkFrames)
	for {
		if !r.anyone(time.Now()) {
			<-r.wanted
			continue
		}
		c, err := net.Dial("unix", sockPath)
		if err != nil {
			log.Printf("pcm socket: %v (retrying)", err)
			time.Sleep(2 * time.Second)
			continue
		}
		log.Printf("pcm socket %s connected", sockPath)
		for r.anyone(time.Now()) {
			c.SetReadDeadline(time.Now().Add(2 * time.Second))
			if _, err = io.ReadFull(c, buf); err != nil {
				break
			}
			for i := range mono {
				left := int16(binary.LittleEndian.Uint16(buf[8+i*4:]))
				right := int16(binary.LittleEndian.Uint16(buf[10+i*4:]))
				mono[i] = (float64(left) + float64(right)) / 65536
			}
			now := time.Now()
			r.setBands(an.bands(mono, now), now)
		}
		c.Close()
		if err != nil {
			log.Printf("pcm socket closed: %v", err)
			time.Sleep(time.Second)
		} else {
			log.Printf("pcm socket closed: nobody asks")
		}
	}
}

func main() {
	listen := flag.String("listen", ":7092", "UDP address for the Pico's requests")
	vuSock := flag.String("vu", "/tmp/groove-vu.sock", "groove-detector VU socket")
	pcmSock := flag.String("pcm", "/tmp/groove-pcm-live.sock", "groove-detector live PCM socket")
	chunk := flag.Int("chunk-frames", 2048, "frames in one PCM chunk (the detector's buffer_frames)")
	rate := flag.Float64("rate", 44100, "the PCM's sample rate")
	gate := flag.String("gate", "/tmp/groove-gate.json", "groove-detector gate file")
	catalog := flag.String("catalog", "http://127.0.0.1:7073", "groove-catalog (the stylus's wear)")
	flag.Parse()

	if *chunk < 256 || *chunk&(*chunk-1) != 0 {
		log.Fatalf("chunk-frames %d: a power of two, 256 or more", *chunk)
	}
	addr, err := net.ResolveUDPAddr("udp", *listen)
	if err != nil {
		log.Fatal(err)
	}
	conn, err := net.ListenUDP("udp", addr)
	if err != nil {
		log.Fatal(err)
	}
	log.Printf("mr780-vu-relay on udp %s, vu %s, pcm %s (%d frames), gate %s, catalog %s",
		*listen, *vuSock, *pcmSock, *chunk, *gate, *catalog)

	r := newRelay()
	go r.watchGate(*gate, 500*time.Millisecond)
	st := newStylus(*catalog)
	go st.refresh()
	go r.serveSubscriptions(conn, st)
	go r.pumpBands(*pcmSock, *chunk, *rate)
	r.pumpVU(*vuSock, conn)
}
