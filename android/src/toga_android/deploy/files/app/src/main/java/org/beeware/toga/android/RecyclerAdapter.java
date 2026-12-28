package org.beeware.toga.android;

import android.view.View;
import android.view.ViewGroup;

import androidx.recyclerview.widget.RecyclerView;

/**
 * A RecyclerView adapter that passes its work to a delegate.
 *
 * RecyclerView.Adapter and RecyclerView.ViewHolder are abstract classes, so
 * Python code can only subclass them with a Chaquopy static proxy, which every
 * app would have to declare in its build configuration. Delegate is an
 * interface, so Python code can implement it with a dynamic proxy instead.
 */
public class RecyclerAdapter extends RecyclerView.Adapter<RecyclerAdapter.Holder> {

    public interface Delegate {
        int getItemCount();

        int getItemViewType(int position);

        View onCreateView(ViewGroup parent, int viewType);

        void onBindView(View view, int position);
    }

    public static class Holder extends RecyclerView.ViewHolder {
        public Holder(View itemView) {
            super(itemView);
        }
    }

    private final Delegate delegate;

    public RecyclerAdapter(Delegate delegate) {
        this.delegate = delegate;
    }

    @Override
    public int getItemCount() {
        return delegate.getItemCount();
    }

    @Override
    public int getItemViewType(int position) {
        return delegate.getItemViewType(position);
    }

    @Override
    public Holder onCreateViewHolder(ViewGroup parent, int viewType) {
        return new Holder(delegate.onCreateView(parent, viewType));
    }

    @Override
    public void onBindViewHolder(Holder holder, int position) {
        delegate.onBindView(holder.itemView, position);
    }
}
