package main

// The stylus's wear, for the bottom line of the MR 780's display on the inputs with a turntable (docs/stylus.md):
// what is read from groove-catalog, when, and the answer to "MRS1". The answer to "MRS2", the wear on each input, is in
// stylus_inputs.go.
//
// The catalog is read at most once a minute, and only while a Pico has asked in the last few minutes; each request is
// answered at once, to whoever asked, with what was last read.
//
//	Pico  -> relay  "MRS1"                                     a Pico whose firmware knows of one stylus only
//	relay -> Pico   "MS" 0x01 flags  uint16 hours  uint8 wear      7 bytes, little-endian
//	                flags: bit 0 the catalog was read, bit 1 a stylus is mounted (only then hours and wear count)
//	                hours rounded, at most 65535; wear the percentage rounded, at most 255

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

const stylusMsg = "MRS1"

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
		s.putNumbers(p[4:])
	}
	return p
}

func (s stylusReading) String() string {
	return fmt.Sprintf("read=%v mounted=%v %d h %d %%", s.read, s.mounted, s.hours, s.wear)
}

// putNumbers writes the hours and the wear, 3 bytes, as both answers carry them.
func (s stylusReading) putNumbers(p []byte) {
	binary.LittleEndian.PutUint16(p, uint16(clamp(s.hours, 0xFFFF)))
	p[2] = byte(clamp(s.wear, 0xFF))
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
	Active  bool          `json:"active"`
	Metrics stylusMetrics `json:"metrics"`
}

type stylusMetrics struct {
	Hours float64 `json:"stylus_hours_total"`
	Wear  float64 `json:"wear_percent"`
}

func (m stylusMetrics) reading() stylusReading {
	return stylusReading{read: true, mounted: true, hours: int(math.Round(m.Hours)), wear: int(math.Round(m.Wear))}
}

// cached is something of the catalog's, read again only while a Pico asks for it.
type cached[T fmt.Stringer] struct {
	fetch func() (T, error)

	mu      sync.Mutex
	reading T // the zero T: not read
	readAt  time.Time
	askedAt time.Time
	kick    chan struct{}
}

func newCached[T fmt.Stringer](fetch func() (T, error)) *cached[T] {
	return &cached[T]{fetch: fetch, kick: make(chan struct{}, 1)}
}

// asked records a Pico's request and gives the last reading. One older than stylusEvery is renewed in the
// background; the Pico gets the new one at its next request.
func (c *cached[T]) asked(now time.Time) T {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.askedAt = now
	if c.readAt.IsZero() || now.Sub(c.readAt) >= stylusEvery {
		select {
		case c.kick <- struct{}{}:
		default:
		}
	}
	return c.reading
}

// refresh reads the catalog when asked to, and only while someone asked lately.
func (c *cached[T]) refresh() {
	for range c.kick {
		c.mu.Lock()
		interested := time.Since(c.askedAt) < stylusInterest
		c.mu.Unlock()
		if !interested {
			continue
		}
		r, err := c.fetch()
		if err != nil {
			log.Printf("stylus: %v", err)
		}
		c.mu.Lock()
		if err == nil && r.String() != c.reading.String() {
			log.Printf("stylus: %s", r)
		}
		c.reading, c.readAt = r, time.Now() // a failed read answers "not read" until the next one
		c.mu.Unlock()
	}
}

// catalog is groove-catalog's HTTP address.
type catalog struct {
	url    string
	client *http.Client
}

func newCatalog(url string) catalog {
	return catalog{url: url, client: &http.Client{Timeout: 2 * time.Second}}
}

func (c catalog) get(path string, into any) error {
	resp, err := c.client.Get(c.url + path)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("%s: %s", c.url+path, resp.Status)
	}
	return json.NewDecoder(resp.Body).Decode(into)
}

// stylus reads the one stylus the catalog gives a client that knows nothing of turntables.
func (c catalog) stylus() (stylusReading, error) {
	var s catalogStylus
	if err := c.get("/catalog/stylus", &s); err != nil {
		return stylusReading{}, err
	}
	if !s.Active {
		return stylusReading{read: true}, nil
	}
	return s.Metrics.reading(), nil
}
