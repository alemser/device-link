package main

// The stylus's wear, for the bottom line of the MR 780's display on the inputs with a turntable (docs/stylus.md).
//
// groove-catalog keeps the stylus's hours and wear (GET /catalog/stylus). The relay reads it at most once a minute,
// and only while a Pico has asked in the last few minutes, and answers each request with what it last read:
//
//	Pico  -> relay  "MRS1"
//	relay -> Pico   "MS" 0x01 flags  uint16 hours  uint8 wear      7 bytes, little-endian
//	                flags: bit 0 the catalog was read, bit 1 a stylus is mounted (only then hours and wear count)
//	                hours rounded, at most 65535; wear the percentage rounded, at most 255
//
// The answer goes back to whoever asked, at once: there is no subscription. The Pico asks every minute.

import (
	"encoding/binary"
	"encoding/json"
	"fmt"
	"log"
	"math"
	"net/http"
	"sync"
	"time"
)

const (
	stylusSize     = 7
	stylusVersion  = 1
	stylusEvery    = time.Minute     // the catalog read at most this often
	stylusInterest = 5 * time.Minute // no request for this long: the catalog is left alone

	stylusRead    = 1 << 0
	stylusMounted = 1 << 1
)

var stylusMsg = []byte("MRS1")

// stylusReading is the catalog's answer, as it goes to the Pico.
type stylusReading struct {
	read, mounted bool
	hours, wear   int
}

func (s stylusReading) packet() []byte {
	p := make([]byte, stylusSize)
	p[0], p[1], p[2] = 'M', 'S', stylusVersion
	if s.read {
		p[3] |= stylusRead
	}
	if s.mounted {
		p[3] |= stylusMounted
		binary.LittleEndian.PutUint16(p[4:], uint16(clamp(s.hours, 0xFFFF)))
		p[6] = byte(clamp(s.wear, 0xFF))
	}
	return p
}

func clamp(v, top int) int {
	if v < 0 {
		return 0
	}
	if v > top {
		return top
	}
	return v
}

// catalogStylus is the part of groove-catalog's GET /catalog/stylus the display needs.
type catalogStylus struct {
	Active  bool `json:"active"`
	Metrics struct {
		Hours float64 `json:"stylus_hours_total"`
		Wear  float64 `json:"wear_percent"`
	} `json:"metrics"`
}

type stylus struct {
	url    string
	client *http.Client

	mu      sync.Mutex
	reading stylusReading
	readAt  time.Time
	askedAt time.Time
	kick    chan struct{}
}

func newStylus(catalog string) *stylus {
	return &stylus{url: catalog + "/catalog/stylus", client: &http.Client{Timeout: 2 * time.Second},
		kick: make(chan struct{}, 1)}
}

// asked records a Pico's request and gives the answer: the last reading. A reading older than stylusEvery is renewed
// in the background; the Pico gets the new one at its next request.
func (s *stylus) asked(now time.Time) []byte {
	s.mu.Lock()
	s.askedAt = now
	stale := s.readAt.IsZero() || now.Sub(s.readAt) >= stylusEvery
	p := s.reading.packet()
	s.mu.Unlock()
	if stale {
		select {
		case s.kick <- struct{}{}:
		default:
		}
	}
	return p
}

func (s *stylus) fetch() (stylusReading, error) {
	resp, err := s.client.Get(s.url)
	if err != nil {
		return stylusReading{}, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return stylusReading{}, fmt.Errorf("%s: %s", s.url, resp.Status)
	}
	var c catalogStylus
	if err := json.NewDecoder(resp.Body).Decode(&c); err != nil {
		return stylusReading{}, err
	}
	r := stylusReading{read: true, mounted: c.Active}
	if c.Active {
		r.hours, r.wear = int(math.Round(c.Metrics.Hours)), int(math.Round(c.Metrics.Wear))
	}
	return r, nil
}

// refresh reads the catalog when asked to, and only while someone asked lately.
func (s *stylus) refresh() {
	for range s.kick {
		s.mu.Lock()
		interested := time.Since(s.askedAt) < stylusInterest
		s.mu.Unlock()
		if !interested {
			continue
		}
		r, err := s.fetch()
		if err != nil {
			log.Printf("stylus: %v", err)
		}
		s.mu.Lock()
		if err == nil && r != s.reading {
			log.Printf("stylus: mounted=%v %d h %d %%", r.mounted, r.hours, r.wear)
		}
		s.reading, s.readAt = r, time.Now() // a failed read answers "not read" until the next one
		s.mu.Unlock()
	}
}
