// Package rates prices parcels.
package rates

// Rate returns the price in cents of a parcel of the given weight in grams.
func Rate(grams int) int {
	if grams > 1000 {
		return 500
	}
	return 200
}
