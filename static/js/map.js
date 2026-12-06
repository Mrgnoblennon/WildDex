function(cluster) {
                var count = cluster.getChildCount();
                var size = count < 10 ? 24 : (count < 50 ? 29 : 34);
                return L.divIcon({
                    html: '<span style="background:COLOUR">' + count + '</span>',
                    className: 'wd-cluster',
                    iconSize: [size, size]
                });
            }
